import json
import logging
from functools import wraps
from typing import Any, Dict, Optional, Tuple

from flask import Response, g, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from extensions import db
from utils.response import fail

logger = logging.getLogger(__name__)

SENSITIVE_FIELDS = {
    "password",
    "old_password",
    "new_password",
    "password_hash",
    "api_key",
    "secret",
    "token",
}


def _sanitize_data(obj: Any) -> Any:
    """递归脱敏请求参数中的敏感字段，避免明文密码或密钥落入审计日志。"""
    if isinstance(obj, dict):
        sanitized = {}
        for k, v in obj.items():
            if str(k).lower() in SENSITIVE_FIELDS:
                sanitized[k] = "***"
            else:
                sanitized[k] = _sanitize_data(v)
        return sanitized
    if isinstance(obj, list):
        return [_sanitize_data(item) for item in obj]
    return obj


def _collect_request_params() -> str:
    """安全采集当前请求的查询参数、路径参数及请求体。"""
    payload: Dict[str, Any] = {}
    if request.view_args:
        payload["path"] = _sanitize_data(dict(request.view_args))
    if request.args:
        payload["query"] = _sanitize_data(request.args.to_dict(flat=False))
    if request.is_json:
        json_body = request.get_json(silent=True)
        if json_body is not None:
            payload["body"] = _sanitize_data(json_body)
    elif request.form:
        payload["form"] = _sanitize_data(request.form.to_dict(flat=False))

    try:
        serialized = json.dumps(payload, ensure_ascii=False, default=str)
    except Exception:
        serialized = str(payload)
    return serialized[:2000]


def _extract_operator_info() -> Tuple[Optional[int], Optional[str], Optional[str]]:
    """提取操作人信息（优先读取 JWT / Flask g，未登录请求返回匿名兜底）。"""
    user_id = getattr(g, "current_user_id", None)
    username = getattr(g, "current_username", None)
    role = getattr(g, "current_role", None)

    if user_id is None or username is None or role is None:
        try:
            verify_jwt_in_request(optional=True)
            identity = get_jwt_identity()
            claims = get_jwt() or {}
            if identity is not None and user_id is None:
                try:
                    user_id = int(identity)
                except (ValueError, TypeError):
                    user_id = None
            if username is None:
                username = claims.get("username")
            if role is None:
                role = claims.get("role")
        except Exception:
            pass

    if username is None and request.is_json:
        body = request.get_json(silent=True)
        if isinstance(body, dict) and body.get("username"):
            username = str(body.get("username"))[:50]

    return user_id, username, role


def _extract_result_summary(resp: Any) -> str:
    """从 Flask 视图返回值中提取统一的执行结果摘要。"""
    response_obj = resp
    status_code = 200
    if isinstance(resp, tuple):
        response_obj = resp[0]
        if len(resp) >= 2 and isinstance(resp[1], int):
            status_code = resp[1]

    if isinstance(response_obj, Response):
        status_code = response_obj.status_code
        data = response_obj.get_json(silent=True)
        if isinstance(data, dict):
            code = data.get("code", status_code)
            msg = data.get("msg", "")
            return f"code={code}, msg={msg}"[:500]
        return f"http={status_code}"

    if isinstance(response_obj, dict):
        code = response_obj.get("code", status_code)
        msg = response_obj.get("msg", "")
        return f"code={code}, msg={msg}"[:500]

    return f"http={status_code}"


def role_required(*roles: str):
    """
    基于 JWT 的角色权限校验装饰器。
    用法：@role_required("admin") 或 @role_required("admin", "dispatch")
    越权访问统一返回 403。
    """

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            identity = get_jwt_identity()
            user_id = None
            if identity is not None:
                try:
                    user_id = int(identity)
                except (ValueError, TypeError):
                    user_id = None

            # 每次请求都读取最新账号状态与角色，确保停用或角色调整后旧 token 立即失效。
            from models.system import SystemUser

            user = db.session.get(SystemUser, user_id) if user_id is not None else None
            if not user or user.status != 1:
                return fail(msg="账号不存在或已被禁用", code=401)

            user_role = user.role
            username = user.username
            warehouse_id = user.warehouse_id

            if user_role == "wh":
                from models.monitor import Warehouse

                warehouse = (
                    db.session.get(Warehouse, warehouse_id)
                    if warehouse_id is not None
                    else None
                )
                if warehouse is None or not warehouse.is_active:
                    return fail(msg="所辖粮库不存在或已停用，无法访问业务数据", code=403)

            g.current_user_id = user_id
            g.current_username = username
            g.current_role = user_role
            g.current_warehouse_id = warehouse_id

            if roles and user_role not in roles:
                return fail(msg="权限不足，禁止访问该功能", code=403)

            return fn(*args, **kwargs)

        return wrapper

    return decorator


def audit_log(action: str):
    """
    操作审计日志装饰器：自动记录操作人、角色、接口、参数及执行结果至 t_audit_log。
    """

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            params_str = _collect_request_params()
            endpoint = f"{request.method} {request.path}"
            result_text = "success"
            response = None
            raised_exc: Optional[Exception] = None

            try:
                response = fn(*args, **kwargs)
                result_text = _extract_result_summary(response)
                return response
            except Exception as exc:
                raised_exc = exc
                result_text = f"error={exc.__class__.__name__}: {str(exc)}"[:500]
                raise
            finally:
                try:
                    from models.system import AuditLog

                    user_id, username, role = _extract_operator_info()
                    log_entry = AuditLog(
                        user_id=user_id,
                        username=username or "anonymous",
                        role=role or "anonymous",
                        action=action,
                        endpoint=endpoint[:255],
                        params=params_str,
                        result=result_text[:500],
                    )
                    db.session.add(log_entry)
                    db.session.commit()
                except Exception as log_exc:
                    db.session.rollback()
                    logger.warning(
                        "审计日志写入失败 (action=%s, endpoint=%s): %s",
                        action,
                        endpoint,
                        log_exc,
                    )
                    if raised_exc is None:
                        pass

        return wrapper

    return decorator
