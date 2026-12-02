"""
子任务 A：系统基础管理模块控制层 (SS-01)。

导出蓝图 `auth_sys_bp`（由应用入口统一以 `url_prefix="/api/v1"` 注册），提供：
1. 用户认证登录 (`POST /auth/login`)
2. 系统用户 RBAC 管理 (`GET/POST /users`, `PUT/DELETE /users/<id>`)
3. 粮库节点档案管理 (`GET/POST /warehouses`, `PUT/DELETE /warehouses/<id>`)
4. 风险预警规则配置与缓存刷新 (`GET/POST /rules`, `PUT/DELETE /rules/<id>`)
5. 外部数据源接口配置与连通性探活 (`GET/POST /sources`, `PUT /sources/<id>`, `POST /sources/<id>/test`)
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from flask import Blueprint, g, request
from flask_jwt_extended import create_access_token
import requests
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from extensions import db
from models.business import AlertRule
from models.monitor import Warehouse
from models.system import ApiConfig, SystemUser
from utils.cache import set as cache_set
from utils.decorators import audit_log, role_required
from utils.response import fail, ok

logger = logging.getLogger(__name__)

auth_sys_bp = Blueprint("auth_sys", __name__)

VALID_ROLES = ("admin", "dispatch", "wh")
VALID_WAREHOUSE_STATUS = ("NORMAL", "WARNING", "DANGER")
VALID_RULE_CATEGORIES = ("temp", "humidity", "stock", "weather", "road")
VALID_RULE_OPERATORS = (">", "<", ">=", "<=", "=")
VALID_RISK_LEVELS = ("高", "中", "低")
VALID_CONN_STATUS = ("NORMAL", "DISCONNECTED")

ALERT_RULES_CACHE_KEY = "alert_rules:enabled"
ALERT_RULES_CACHE_TTL = 3600

WAREHOUSE_STATUS_FILTER_MAP = {
    "NORMAL": ("NORMAL",),
    "WARNING": ("WARNING",),
    "DANGER": ("DANGER",),
    "正常": ("NORMAL",),
    "预警": ("WARNING",),
    "关注": ("WARNING",),
    "危险": ("DANGER",),
    "高危": ("DANGER",),
    "异常": ("WARNING", "DANGER"),
}


def _get_json_body() -> Dict[str, Any]:
    """安全解析 JSON 请求体，非对象输入返回空字典。"""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _parse_int(
    value: Any,
    field_label: str,
    allow_none: bool = False,
) -> Tuple[Optional[int], Optional[str]]:
    """严格解析整型参数（拦截 bool、空串及非整数字符）。"""
    if value is None or (isinstance(value, str) and value.strip() == ""):
        if allow_none:
            return None, None
        return None, f"{field_label}不能为空"
    if isinstance(value, bool):
        return None, f"{field_label}必须为有效整数"
    if isinstance(value, int):
        return value, None
    if isinstance(value, str):
        raw = value.strip()
        try:
            return int(raw), None
        except ValueError:
            return None, f"{field_label}必须为有效整数"
    return None, f"{field_label}必须为有效整数"


def _parse_decimal(
    value: Any,
    field_label: str,
    allow_none: bool = False,
) -> Tuple[Optional[Decimal], Optional[str]]:
    """严格解析有限十进制数值（拦截 bool、NaN、Infinity 与乱码）。"""
    if value is None or (isinstance(value, str) and value.strip() == ""):
        if allow_none:
            return None, None
        return None, f"{field_label}不能为空"
    if isinstance(value, bool):
        return None, f"{field_label}必须为有效数值"
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError):
        return None, f"{field_label}必须为有效数值"
    if not dec.is_finite():
        return None, f"{field_label}必须为有效数值"
    return dec, None


def _parse_bool(value: Any, field_label: str) -> Tuple[Optional[bool], Optional[str]]:
    """解析布尔字段，兼容 bool、0/1 及常见布尔字符串。"""
    if isinstance(value, bool):
        return value, None
    if isinstance(value, int) and value in (0, 1):
        return bool(value), None
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("1", "true", "yes", "on"):
            return True, None
        if lowered in ("0", "false", "no", "off"):
            return False, None
    return None, f"{field_label}必须为布尔值"


def _serialize_user(user: SystemUser) -> Dict[str, Any]:
    data = user.to_dict()
    data["warehouse_name"] = user.warehouse.name if user.warehouse else None
    return data


def _serialize_rule(rule: AlertRule) -> Dict[str, Any]:
    data = rule.to_dict()
    data["warehouse_name"] = rule.warehouse.name if rule.warehouse else None
    return data


def _refresh_enabled_rules_cache() -> List[Dict[str, Any]]:
    """重新查询全部启用中的预警规则并刷新公共缓存 Key。"""
    enabled_rules = (
        AlertRule.query.filter_by(is_enabled=True)
        .order_by(AlertRule.id.asc())
        .all()
    )
    rules_payload = [rule.to_dict() for rule in enabled_rules]
    cache_set(
        ALERT_RULES_CACHE_KEY,
        rules_payload,
        ttl=ALERT_RULES_CACHE_TTL,
    )
    return rules_payload


# =============================================================================
# 1. 认证登录接口
# =============================================================================


@auth_sys_bp.route("/auth/login", methods=["POST"])
@audit_log("用户登录")
def login():
    """用户账号密码登录，签发 JWT 访问凭证。"""
    data = _get_json_body()
    raw_username = data.get("username")
    if raw_username is None or (isinstance(raw_username, str) and not raw_username.strip()):
        raw_username = data.get("account")

    username = raw_username.strip() if isinstance(raw_username, str) else ""
    password = data.get("password")

    if username:
        g.current_username = username[:50]

    if not username or not isinstance(password, str) or not password:
        return fail("账号或密码错误", code=401)

    user = SystemUser.query.filter_by(username=username).first()
    if user is None or user.status != 1 or not user.check_password(password):
        return fail("账号或密码错误", code=401)
    if user.role == "wh":
        warehouse = db.session.get(Warehouse, user.warehouse_id) if user.warehouse_id else None
        if warehouse is None or not warehouse.is_active:
            return fail("所属粮库不存在或已停用，暂无法登录", code=403)

    # 同步操作人上下文，供 @audit_log 准确写入审计记录
    g.current_user_id = user.id
    g.current_username = user.username
    g.current_role = user.role
    g.current_warehouse_id = user.warehouse_id

    token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "user_id": user.id,
            "username": user.username,
            "role": user.role,
            "warehouse_id": user.warehouse_id,
        },
    )
    return ok(
        data={
            "token": token,
            "access_token": token,
            "user": user.to_dict(),
        },
        msg="登录成功",
    )


# =============================================================================
# 2. 系统用户管理接口 (/users)
# =============================================================================


@auth_sys_bp.route("/users", methods=["GET"])
@role_required("admin")
def list_users():
    """查询系统用户列表（仅 admin）。"""
    query = SystemUser.query

    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        like_pattern = f"%{keyword}%"
        query = query.filter(
            or_(
                SystemUser.username.ilike(like_pattern),
                SystemUser.real_name.ilike(like_pattern),
            )
        )

    role = (request.args.get("role") or "").strip()
    if role:
        if role not in VALID_ROLES:
            return fail("角色筛选参数不合法，仅支持 admin/dispatch/wh", code=400)
        query = query.filter(SystemUser.role == role)

    raw_status = request.args.get("status")
    if raw_status is not None and str(raw_status).strip() != "":
        status_val, err = _parse_int(raw_status, "账号状态")
        if err or status_val not in (0, 1):
            return fail("账号状态参数仅支持 0 或 1", code=400)
        query = query.filter(SystemUser.status == status_val)

    raw_wh_id = request.args.get("warehouse_id")
    if raw_wh_id is not None and str(raw_wh_id).strip() != "":
        wh_id, err = _parse_int(raw_wh_id, "所属粮库ID")
        if err:
            return fail(err, code=400)
        query = query.filter(SystemUser.warehouse_id == wh_id)

    users = query.order_by(SystemUser.id.asc()).all()
    items = [_serialize_user(u) for u in users]
    return ok({"items": items, "total": len(items)})


@auth_sys_bp.route("/users", methods=["POST"])
@role_required("admin")
@audit_log("新增系统用户")
def create_user():
    """新增系统用户（仅 admin）。"""
    data = _get_json_body()

    username = data.get("username")
    username = username.strip() if isinstance(username, str) else ""
    if not username or len(username) > 50:
        return fail("登录账号不能为空且长度不能超过 50 个字符", code=400)

    password = data.get("password")
    if not isinstance(password, str) or not password.strip():
        return fail("登录密码不能为空", code=400)

    raw_real_name = data.get("real_name")
    if raw_real_name is None:
        raw_real_name = data.get("name")
    real_name = raw_real_name.strip() if isinstance(raw_real_name, str) else ""
    if not real_name or len(real_name) > 50:
        return fail("真实姓名不能为空且长度不能超过 50 个字符", code=400)

    role = data.get("role")
    role = role.strip() if isinstance(role, str) else ""
    if role not in VALID_ROLES:
        return fail("角色不合法，仅支持 admin、dispatch、wh", code=400)

    warehouse_id, wh_err = _parse_int(
        data.get("warehouse_id"), "所属粮库ID", allow_none=True
    )
    if wh_err:
        return fail(wh_err, code=400)

    if role == "wh":
        if warehouse_id is None:
            return fail("粮库管理员(wh)角色必须绑定有效的所属粮库", code=400)
        bound_warehouse = db.session.get(Warehouse, warehouse_id)
        if bound_warehouse is None or not bound_warehouse.is_active:
            return fail("绑定的所属粮库不存在", code=400)
    else:
        if warehouse_id is not None:
            return fail("非粮库管理员角色的所属粮库(warehouse_id)必须为空", code=400)

    status_val = 1
    if "status" in data and data["status"] is not None and str(data["status"]).strip() != "":
        parsed_status, status_err = _parse_int(data["status"], "账号状态")
        if status_err or parsed_status not in (0, 1):
            return fail("账号状态仅支持 1(启用) 或 0(禁用)", code=400)
        status_val = parsed_status

    if SystemUser.query.filter_by(username=username).first() is not None:
        return fail(f"登录账号 '{username}' 已存在", code=400)

    user = SystemUser(
        username=username,
        real_name=real_name,
        role=role,
        warehouse_id=warehouse_id,
        status=status_val,
    )
    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("用户保存失败，请检查账号唯一性及角色粮库绑定约束", code=400)

    return ok(_serialize_user(user), msg="用户创建成功")


@auth_sys_bp.route("/users/<int:user_id>", methods=["PUT"])
@role_required("admin")
@audit_log("修改系统用户")
def update_user(user_id: int):
    """修改系统用户信息（仅 admin）。"""
    user = db.session.get(SystemUser, user_id)
    if user is None:
        return fail("用户不存在", code=404)

    data = _get_json_body()

    if "username" in data:
        new_username = data["username"].strip() if isinstance(data["username"], str) else ""
        if not new_username or len(new_username) > 50:
            return fail("登录账号不能为空且长度不能超过 50 个字符", code=400)
        existing = SystemUser.query.filter(
            SystemUser.username == new_username,
            SystemUser.id != user.id,
        ).first()
        if existing is not None:
            return fail(f"登录账号 '{new_username}' 已被占用", code=400)
        user.username = new_username

    if "real_name" in data or "name" in data:
        raw_name = data.get("real_name") if "real_name" in data else data.get("name")
        new_real_name = raw_name.strip() if isinstance(raw_name, str) else ""
        if not new_real_name or len(new_real_name) > 50:
            return fail("真实姓名不能为空且长度不能超过 50 个字符", code=400)
        user.real_name = new_real_name

    target_role = user.role
    if "role" in data:
        new_role = data["role"].strip() if isinstance(data["role"], str) else ""
        if new_role not in VALID_ROLES:
            return fail("角色不合法，仅支持 admin、dispatch、wh", code=400)
        target_role = new_role

    if "warehouse_id" in data:
        target_warehouse_id, wh_err = _parse_int(
            data.get("warehouse_id"), "所属粮库ID", allow_none=True
        )
        if wh_err:
            return fail(wh_err, code=400)
    else:
        target_warehouse_id = user.warehouse_id if target_role == "wh" else None

    if target_role == "wh":
        if target_warehouse_id is None:
            return fail("粮库管理员(wh)角色必须绑定有效的所属粮库", code=400)
        bound_warehouse = db.session.get(Warehouse, target_warehouse_id)
        if bound_warehouse is None or not bound_warehouse.is_active:
            return fail("绑定的所属粮库不存在", code=400)
    else:
        if target_warehouse_id is not None:
            return fail("非粮库管理员角色的所属粮库(warehouse_id)必须为空", code=400)

    user.role = target_role
    user.warehouse_id = target_warehouse_id

    if "status" in data and data["status"] is not None and str(data["status"]).strip() != "":
        new_status, status_err = _parse_int(data["status"], "账号状态")
        if status_err or new_status not in (0, 1):
            return fail("账号状态仅支持 1(启用) 或 0(禁用)", code=400)
        if user.id == g.current_user_id and new_status == 0:
            return fail("禁止禁用当前登录自身账号", code=400)
        user.status = new_status

    if "password" in data and data["password"] is not None:
        if not isinstance(data["password"], str):
            return fail("密码格式不合法", code=400)
        if data["password"] != "":
            if not data["password"].strip():
                return fail("登录密码不能为纯空格", code=400)
            user.set_password(data["password"])

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("用户更新失败，请检查账号唯一性及角色粮库绑定约束", code=400)

    return ok(_serialize_user(user), msg="用户信息更新成功")


@auth_sys_bp.route("/users/<int:user_id>", methods=["DELETE"])
@role_required("admin")
@audit_log("停用系统用户")
def delete_user(user_id: int):
    """停用系统用户（仅 admin），保留历史业务记录。"""
    if user_id == g.current_user_id:
        return fail("禁止删除当前登录自身账号", code=400)

    user = db.session.get(SystemUser, user_id)
    if user is None:
        return fail("用户不存在", code=404)

    user.status = 0
    db.session.commit()

    return ok({"id": user_id, "status": 0}, msg="账号已停用，历史记录已保留")


# =============================================================================
# 3. 粮库节点档案管理接口 (/warehouses)
# =============================================================================


@auth_sys_bp.route("/warehouses", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def list_warehouses():
    """查询粮库列表（wh 角色仅返回本管辖粮库）。"""
    query = Warehouse.query

    include_inactive = request.args.get("include_inactive", "").strip().lower()
    if include_inactive in ("1", "true", "yes") and g.current_role != "admin":
        return fail("仅系统管理员可查看已停用粮库", code=403)
    if include_inactive not in ("1", "true", "yes"):
        query = query.filter(Warehouse.is_active.is_(True))

    if g.current_role == "wh":
        if g.current_warehouse_id is None:
            return ok({"items": [], "total": 0})
        query = query.filter(Warehouse.id == g.current_warehouse_id)

    keyword = (request.args.get("keyword") or "").strip()

    raw_status = (request.args.get("status") or "").strip()
    if raw_status and raw_status not in ("all", "ALL", "全部", "全部运行状态"):
        mapped_statuses = WAREHOUSE_STATUS_FILTER_MAP.get(raw_status.upper()) or WAREHOUSE_STATUS_FILTER_MAP.get(raw_status)
        if not mapped_statuses:
            return fail("粮库状态筛选参数不合法，仅支持 NORMAL/WARNING/DANGER", code=400)
        query = query.filter(Warehouse.status.in_(mapped_statuses))

    wh_type = (request.args.get("type") or "").strip()
    if wh_type:
        query = query.filter(Warehouse.type == wh_type)

    warehouses = query.order_by(Warehouse.id.asc()).all()
    wh_ids = [w.id for w in warehouses]

    # 聚合每座粮库的实时库容使用率与最近预警明细（用于状态徽标 300ms Tooltip 展示，严格遵循角色隔离）
    stock_sum_by_wh: Dict[int, float] = {}
    alerts_by_wh: Dict[int, list] = {}
    pending_count_by_wh: Dict[int, int] = {}
    if wh_ids:
        from models.business import RiskAlert
        from models.monitor import GrainStock
        from sqlalchemy import case as sa_case

        for st in GrainStock.query.filter(GrainStock.warehouse_id.in_(wh_ids)).all():
            stock_sum_by_wh[st.warehouse_id] = stock_sum_by_wh.get(st.warehouse_id, 0.0) + float(st.quantity or 0)

        alert_wh_ids = (
            [int(g.current_warehouse_id)]
            if g.current_role == "wh" and g.current_warehouse_id is not None
            else wh_ids
        )
        status_priority = sa_case((RiskAlert.status == "PENDING", 0), else_=1)
        risk_priority = sa_case(
            (RiskAlert.risk_level == "高", 1),
            (RiskAlert.risk_level == "中", 2),
            (RiskAlert.risk_level == "低", 3),
            else_=4,
        )
        all_wh_alerts = (
            RiskAlert.query.filter(RiskAlert.warehouse_id.in_(alert_wh_ids))
            .order_by(status_priority.asc(), risk_priority.asc(), RiskAlert.created_at.desc(), RiskAlert.id.desc())
            .all()
        )
        for al in all_wh_alerts:
            if al.status == "PENDING":
                pending_count_by_wh[al.warehouse_id] = pending_count_by_wh.get(al.warehouse_id, 0) + 1
            bucket = alerts_by_wh.setdefault(al.warehouse_id, [])
            if len(bucket) < 5:
                bucket.append(
                    {
                        "id": al.id,
                        "alert_code": f"AL{int(al.id):06d}",
                        "alert_type": al.alert_type,
                        "metric_value": al.metric_value,
                        "risk_level": al.risk_level,
                        "status": al.status,
                        "created_at": al.created_at.strftime("%Y-%m-%d %H:%M:%S") if al.created_at else "",
                    }
                )

    items = []
    kw_tokens = [tok.strip().lower() for tok in keyword.split() if tok.strip()]
    for w in warehouses:
        d = w.to_dict()
        d["warehouse_code"] = f"WH{int(w.id):04d}"
        cap_val = float(w.capacity or 0)
        used_val = round(stock_sum_by_wh.get(w.id, 0.0), 2)
        usage_rate = round((used_val / cap_val) * 100.0, 2) if cap_val > 0 else 0.0
        d["total_stock"] = used_val
        d["capacity_usage_rate"] = usage_rate
        d["alert_summary"] = {
            "pending_count": pending_count_by_wh.get(w.id, 0),
            "recent_alerts": alerts_by_wh.get(w.id, []),
        }
        if kw_tokens:
            # 仅检索主要相关字段：粮库编号、名称、地址、负责人、粮库类型
            hay = " ".join(
                str(v)
                for v in (
                    d["warehouse_code"],
                    w.name,
                    w.address,
                    w.manager_name,
                    w.type,
                )
                if v
            ).lower()
            if not all(tok in hay for tok in kw_tokens):
                continue
        items.append(d)
    return ok({"items": items, "total": len(items)})


@auth_sys_bp.route("/warehouses", methods=["POST"])
@role_required("admin")
@audit_log("新增粮库档案")
def create_warehouse():
    """新增粮库节点档案（仅 admin）。"""
    data = _get_json_body()

    name = data.get("name").strip() if isinstance(data.get("name"), str) else ""
    if not name or len(name) > 100:
        return fail("粮库名称不能为空且长度不能超过 100 个字符", code=400)

    address = data.get("address").strip() if isinstance(data.get("address"), str) else ""
    if not address or len(address) > 255:
        return fail("粮库详细地址不能为空且长度不能超过 255 个字符", code=400)

    wh_type = data.get("type").strip() if isinstance(data.get("type"), str) else ""
    if not wh_type or len(wh_type) > 50:
        return fail("粮库类型不能为空且长度不能超过 50 个字符", code=400)

    manager_name = (
        data.get("manager_name").strip()
        if isinstance(data.get("manager_name"), str)
        else ""
    )
    if not manager_name or len(manager_name) > 50:
        return fail("负责人姓名不能为空且长度不能超过 50 个字符", code=400)

    lng, err = _parse_decimal(data.get("lng"), "经度(lng)")
    if err:
        return fail(err, code=400)
    if lng < Decimal("-180") or lng > Decimal("180"):
        return fail("经度(lng)必须在 -180 至 180 之间", code=400)

    lat, err = _parse_decimal(data.get("lat"), "纬度(lat)")
    if err:
        return fail(err, code=400)
    if lat < Decimal("-90") or lat > Decimal("90"):
        return fail("纬度(lat)必须在 -90 至 90 之间", code=400)

    capacity, err = _parse_decimal(data.get("capacity"), "总库容(capacity)")
    if err:
        return fail(err, code=400)
    if capacity <= Decimal("0") or capacity > Decimal("9999999999.99"):
        return fail("总库容(capacity)必须大于 0 且不超过 9999999999.99 吨", code=400)

    current_temp, err = _parse_decimal(
        data.get("current_temp"), "当前仓温(current_temp)", allow_none=True
    )
    if err:
        return fail(err, code=400)
    if current_temp is not None and (current_temp < Decimal("-40") or current_temp > Decimal("80")):
        return fail("当前仓温必须在 -40℃ 至 80℃ 之间", code=400)

    current_humidity, err = _parse_decimal(
        data.get("current_humidity"), "当前湿度(current_humidity)", allow_none=True
    )
    if err:
        return fail(err, code=400)
    if current_humidity is not None and (
        current_humidity < Decimal("0") or current_humidity > Decimal("100")
    ):
        return fail("当前湿度必须在 0% 至 100% 之间", code=400)

    status = "NORMAL"
    if "status" in data and data["status"] is not None and str(data["status"]).strip() != "":
        status = str(data["status"]).strip().upper()
        if status not in VALID_WAREHOUSE_STATUS:
            return fail("粮库运行状态仅支持 NORMAL、WARNING、DANGER", code=400)

    warehouse = Warehouse(
        name=name,
        address=address,
        lng=lng.quantize(Decimal("0.000001")),
        lat=lat.quantize(Decimal("0.000001")),
        capacity=capacity.quantize(Decimal("0.01")),
        type=wh_type,
        current_temp=current_temp.quantize(Decimal("0.01")) if current_temp is not None else None,
        current_humidity=current_humidity.quantize(Decimal("0.01")) if current_humidity is not None else None,
        status=status,
        manager_name=manager_name,
    )

    try:
        db.session.add(warehouse)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("粮库档案保存失败，请检查输入数据", code=400)

    return ok(warehouse.to_dict(), msg="粮库创建成功")


@auth_sys_bp.route("/warehouses/<int:warehouse_id>", methods=["PUT"])
@role_required("admin")
@audit_log("修改粮库档案")
def update_warehouse(warehouse_id: int):
    """修改粮库节点档案（仅 admin）。"""
    warehouse = db.session.get(Warehouse, warehouse_id)
    if warehouse is None:
        return fail("粮库不存在", code=404)

    data = _get_json_body()

    # 温湿度与告警运行状态属于现场数据，不能通过档案维护接口手工改写。
    if any(key in data for key in ("current_temp", "current_humidity", "status")):
        return fail("温湿度与运行状态属于现场数据，不能通过档案接口修改", code=400)

    if "name" in data:
        name = data["name"].strip() if isinstance(data["name"], str) else ""
        if not name or len(name) > 100:
            return fail("粮库名称不能为空且长度不能超过 100 个字符", code=400)
        warehouse.name = name

    if "address" in data:
        address = data["address"].strip() if isinstance(data["address"], str) else ""
        if not address or len(address) > 255:
            return fail("粮库详细地址不能为空且长度不能超过 255 个字符", code=400)
        warehouse.address = address

    if "type" in data:
        wh_type = data["type"].strip() if isinstance(data["type"], str) else ""
        if not wh_type or len(wh_type) > 50:
            return fail("粮库类型不能为空且长度不能超过 50 个字符", code=400)
        warehouse.type = wh_type

    if "manager_name" in data:
        manager_name = (
            data["manager_name"].strip()
            if isinstance(data["manager_name"], str)
            else ""
        )
        if not manager_name or len(manager_name) > 50:
            return fail("负责人姓名不能为空且长度不能超过 50 个字符", code=400)
        warehouse.manager_name = manager_name

    if "lng" in data:
        lng, err = _parse_decimal(data["lng"], "经度(lng)")
        if err:
            return fail(err, code=400)
        if lng < Decimal("-180") or lng > Decimal("180"):
            return fail("经度(lng)必须在 -180 至 180 之间", code=400)
        warehouse.lng = lng.quantize(Decimal("0.000001"))

    if "lat" in data:
        lat, err = _parse_decimal(data["lat"], "纬度(lat)")
        if err:
            return fail(err, code=400)
        if lat < Decimal("-90") or lat > Decimal("90"):
            return fail("纬度(lat)必须在 -90 至 90 之间", code=400)
        warehouse.lat = lat.quantize(Decimal("0.000001"))

    if "capacity" in data:
        capacity, err = _parse_decimal(data["capacity"], "总库容(capacity)")
        if err:
            return fail(err, code=400)
        if capacity <= Decimal("0") or capacity > Decimal("9999999999.99"):
            return fail("总库容(capacity)必须大于 0 且不超过 9999999999.99 吨", code=400)
        warehouse.capacity = capacity.quantize(Decimal("0.01"))

    if "is_active" in data:
        active_value = data["is_active"]
        if isinstance(active_value, bool):
            warehouse.is_active = active_value
        elif active_value in (0, 1, "0", "1"):
            warehouse.is_active = str(active_value) == "1"
        else:
            return fail("粮库启停状态必须为 true/false", code=400)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("粮库信息更新失败，请检查输入数据", code=400)

    return ok(warehouse.to_dict(), msg="粮库信息更新成功")


@auth_sys_bp.route("/warehouses/<int:warehouse_id>", methods=["DELETE"])
@role_required("admin")
@audit_log("停用粮库档案")
def delete_warehouse(warehouse_id: int):
    """停用粮库节点档案，保留历史业务单据与监测记录（仅 admin）。"""
    warehouse = db.session.get(Warehouse, warehouse_id)
    if warehouse is None:
        return fail("粮库不存在", code=404)

    warehouse.is_active = False
    db.session.commit()

    return ok({"id": warehouse_id, "is_active": False}, msg="粮库已停用，历史记录已保留")


# =============================================================================
# 4. 风险预警规则管理接口 (/rules)
# =============================================================================


@auth_sys_bp.route("/rules", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def list_rules():
    """查询风险预警规则列表。"""
    query = AlertRule.query

    if g.current_role == "wh":
        if g.current_warehouse_id is None:
            return fail("当前粮库负责人未绑定有效粮库", code=403)
        query = query.filter(
            or_(
                AlertRule.warehouse_id.is_(None),
                AlertRule.warehouse_id == g.current_warehouse_id,
            )
        )

    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        query = query.filter(AlertRule.rule_name.ilike(f"%{keyword}%"))

    category = (request.args.get("category") or "").strip()
    if category:
        if category not in VALID_RULE_CATEGORIES:
            return fail("监测维度参数不合法", code=400)
        query = query.filter(AlertRule.category == category)

    risk_level = (request.args.get("risk_level") or "").strip()
    if risk_level:
        if risk_level not in VALID_RISK_LEVELS:
            return fail("风险等级参数不合法，仅支持 高/中/低", code=400)
        query = query.filter(AlertRule.risk_level == risk_level)

    raw_enabled = request.args.get("is_enabled")
    if raw_enabled is not None and str(raw_enabled).strip() != "":
        enabled_val, err = _parse_bool(raw_enabled, "启用状态")
        if err:
            return fail(err, code=400)
        query = query.filter(AlertRule.is_enabled == enabled_val)

    raw_wh_id = request.args.get("warehouse_id")
    if raw_wh_id is not None and str(raw_wh_id).strip() != "":
        wh_id, err = _parse_int(raw_wh_id, "作用粮库ID")
        if err:
            return fail(err, code=400)
        query = query.filter(AlertRule.warehouse_id == wh_id)

    rules = query.order_by(AlertRule.id.asc()).all()
    items = [_serialize_rule(r) for r in rules]
    return ok({"items": items, "total": len(items)})


@auth_sys_bp.route("/rules", methods=["POST"])
@role_required("admin")
@audit_log("新增预警规则")
def create_rule():
    """新增风险预警规则（仅 admin），提交后立即刷新启用规则缓存。"""
    data = _get_json_body()

    rule_name = (
        data.get("rule_name").strip() if isinstance(data.get("rule_name"), str) else ""
    )
    if not rule_name or len(rule_name) > 100:
        return fail("规则名称不能为空且长度不能超过 100 个字符", code=400)

    if AlertRule.query.filter_by(rule_name=rule_name).first() is not None:
        return fail(f"预警规则名称 '{rule_name}' 已存在", code=400)

    category = (
        data.get("category").strip() if isinstance(data.get("category"), str) else ""
    )
    if category not in VALID_RULE_CATEGORIES:
        return fail(
            "监测维度(category)不合法，仅支持 temp/humidity/stock/weather/road",
            code=400,
        )

    warehouse_id, wh_err = _parse_int(
        data.get("warehouse_id"), "作用粮库ID", allow_none=True
    )
    if wh_err:
        return fail(wh_err, code=400)
    if warehouse_id is not None and db.session.get(Warehouse, warehouse_id) is None:
        return fail("指定的作用粮库不存在", code=400)

    operator = (
        data.get("operator").strip() if isinstance(data.get("operator"), str) else ""
    )
    if operator not in VALID_RULE_OPERATORS:
        return fail("比较运算符(operator)仅支持 >、<、>=、<=、=", code=400)

    threshold, err = _parse_decimal(data.get("threshold"), "触发阈值(threshold)")
    if err:
        return fail(err, code=400)
    if abs(threshold) > Decimal("9999999999.99"):
        return fail("触发阈值超出允许数值范围", code=400)

    risk_level = (
        data.get("risk_level").strip()
        if isinstance(data.get("risk_level"), str)
        else ""
    )
    if risk_level not in VALID_RISK_LEVELS:
        return fail("风险等级(risk_level)仅支持 高、中、低", code=400)

    trigger_count = 1
    if "trigger_count" in data and data["trigger_count"] is not None and str(data["trigger_count"]).strip() != "":
        parsed_tc, tc_err = _parse_int(data["trigger_count"], "连续超标次数(trigger_count)")
        if tc_err or parsed_tc < 1:
            return fail("连续超标次数(trigger_count)必须为大于等于 1 的整数", code=400)
        trigger_count = parsed_tc

    duration_min = 0
    if "duration_min" in data and data["duration_min"] is not None and str(data["duration_min"]).strip() != "":
        parsed_dm, dm_err = _parse_int(data["duration_min"], "持续分钟(duration_min)")
        if dm_err or parsed_dm < 0:
            return fail("持续分钟(duration_min)必须为大于等于 0 的整数", code=400)
        duration_min = parsed_dm

    is_enabled = True
    if "is_enabled" in data and data["is_enabled"] is not None and str(data["is_enabled"]).strip() != "":
        parsed_en, en_err = _parse_bool(data["is_enabled"], "启用状态(is_enabled)")
        if en_err:
            return fail(en_err, code=400)
        is_enabled = parsed_en

    rule = AlertRule(
        rule_name=rule_name,
        category=category,
        warehouse_id=warehouse_id,
        operator=operator,
        threshold=threshold.quantize(Decimal("0.01")),
        risk_level=risk_level,
        trigger_count=trigger_count,
        duration_min=duration_min,
        is_enabled=is_enabled,
    )

    try:
        db.session.add(rule)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("预警规则保存失败，请检查规则名称唯一性及参数约束", code=400)

    _refresh_enabled_rules_cache()
    triggered_alerts: List[Dict[str, Any]] = []
    if rule.is_enabled:
        try:
            from services.alert_engine import evaluate_rule_across_warehouses

            triggered_alerts = evaluate_rule_across_warehouses(rule.id)
        except Exception:
            logger.warning("新建规则后即时全库巡检失败", exc_info=True)
    resp_data = _serialize_rule(rule)
    resp_data["triggered_count"] = len(triggered_alerts)
    resp_data["triggered_alerts"] = triggered_alerts
    return ok(resp_data, msg="预警规则创建成功")


@auth_sys_bp.route("/rules/<int:rule_id>", methods=["PUT"])
@role_required("admin")
@audit_log("修改预警规则")
def update_rule(rule_id: int):
    """修改风险预警规则（仅 admin），提交后立即刷新启用规则缓存。"""
    rule = db.session.get(AlertRule, rule_id)
    if rule is None:
        return fail("预警规则不存在", code=404)

    data = _get_json_body()

    if "rule_name" in data:
        new_name = (
            data["rule_name"].strip() if isinstance(data["rule_name"], str) else ""
        )
        if not new_name or len(new_name) > 100:
            return fail("规则名称不能为空且长度不能超过 100 个字符", code=400)
        existing = AlertRule.query.filter(
            AlertRule.rule_name == new_name,
            AlertRule.id != rule.id,
        ).first()
        if existing is not None:
            return fail(f"预警规则名称 '{new_name}' 已存在", code=400)
        rule.rule_name = new_name

    if "category" in data:
        category = data["category"].strip() if isinstance(data["category"], str) else ""
        if category not in VALID_RULE_CATEGORIES:
            return fail(
                "监测维度(category)不合法，仅支持 temp/humidity/stock/weather/road",
                code=400,
            )
        rule.category = category

    if "warehouse_id" in data:
        wh_id, wh_err = _parse_int(
            data.get("warehouse_id"), "作用粮库ID", allow_none=True
        )
        if wh_err:
            return fail(wh_err, code=400)
        if wh_id is not None and db.session.get(Warehouse, wh_id) is None:
            return fail("指定的作用粮库不存在", code=400)
        rule.warehouse_id = wh_id

    if "operator" in data:
        operator = data["operator"].strip() if isinstance(data["operator"], str) else ""
        if operator not in VALID_RULE_OPERATORS:
            return fail("比较运算符(operator)仅支持 >、<、>=、<=、=", code=400)
        rule.operator = operator

    if "threshold" in data:
        threshold, err = _parse_decimal(data["threshold"], "触发阈值(threshold)")
        if err:
            return fail(err, code=400)
        if abs(threshold) > Decimal("9999999999.99"):
            return fail("触发阈值超出允许数值范围", code=400)
        rule.threshold = threshold.quantize(Decimal("0.01"))

    if "risk_level" in data:
        risk_level = (
            data["risk_level"].strip() if isinstance(data["risk_level"], str) else ""
        )
        if risk_level not in VALID_RISK_LEVELS:
            return fail("风险等级(risk_level)仅支持 高、中、低", code=400)
        rule.risk_level = risk_level

    if "trigger_count" in data:
        parsed_tc, tc_err = _parse_int(data["trigger_count"], "连续超标次数(trigger_count)")
        if tc_err or parsed_tc < 1:
            return fail("连续超标次数(trigger_count)必须为大于等于 1 的整数", code=400)
        rule.trigger_count = parsed_tc

    if "duration_min" in data:
        parsed_dm, dm_err = _parse_int(data["duration_min"], "持续分钟(duration_min)")
        if dm_err or parsed_dm < 0:
            return fail("持续分钟(duration_min)必须为大于等于 0 的整数", code=400)
        rule.duration_min = parsed_dm

    if "is_enabled" in data:
        parsed_en, en_err = _parse_bool(data["is_enabled"], "启用状态(is_enabled)")
        if en_err:
            return fail(en_err, code=400)
        rule.is_enabled = parsed_en

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("预警规则更新失败，请检查规则名称唯一性及参数约束", code=400)

    _refresh_enabled_rules_cache()
    triggered_alerts: List[Dict[str, Any]] = []
    if rule.is_enabled:
        try:
            from services.alert_engine import evaluate_rule_across_warehouses

            triggered_alerts = evaluate_rule_across_warehouses(rule.id)
        except Exception:
            logger.warning("更新规则后即时全库巡检失败", exc_info=True)
    resp_data = _serialize_rule(rule)
    resp_data["triggered_count"] = len(triggered_alerts)
    resp_data["triggered_alerts"] = triggered_alerts
    return ok(resp_data, msg="预警规则更新成功")


@auth_sys_bp.route("/rules/<int:rule_id>", methods=["DELETE"])
@role_required("admin")
@audit_log("停用预警规则")
def delete_rule(rule_id: int):
    """停用风险预警规则（仅 admin），保留历史告警关联并刷新规则缓存。"""
    rule = db.session.get(AlertRule, rule_id)
    if rule is None:
        return fail("预警规则不存在", code=404)

    rule.is_enabled = False
    db.session.commit()

    _refresh_enabled_rules_cache()
    return ok({"id": rule_id, "is_enabled": False}, msg="预警规则已停用，历史告警记录已保留")


# =============================================================================
# 5. 外部数据源配置与连通性测试接口 (/sources)
# =============================================================================


@auth_sys_bp.route("/sources", methods=["GET"])
@role_required("admin", "dispatch")
def list_sources():
    """查询外部数据源配置列表（admin/dispatch 可查看）。"""
    query = ApiConfig.query

    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        like_pattern = f"%{keyword}%"
        query = query.filter(
            or_(
                ApiConfig.api_name.ilike(like_pattern),
                ApiConfig.base_url.ilike(like_pattern),
            )
        )

    conn_status = (request.args.get("connection_status") or "").strip().upper()
    if conn_status:
        if conn_status not in VALID_CONN_STATUS:
            return fail("连接状态参数仅支持 NORMAL 或 DISCONNECTED", code=400)
        query = query.filter(ApiConfig.connection_status == conn_status)

    sources = query.order_by(ApiConfig.id.asc()).all()
    items = [s.to_dict() for s in sources]
    return ok({"items": items, "total": len(items)})


@auth_sys_bp.route("/sources", methods=["POST"])
@role_required("admin")
@audit_log("新增数据源配置")
def create_source():
    """新增外部数据源配置（仅 admin）。"""
    data = _get_json_body()

    api_name = (
        data.get("api_name").strip() if isinstance(data.get("api_name"), str) else ""
    )
    if not api_name or len(api_name) > 50:
        return fail("数据源名称(api_name)不能为空且长度不能超过 50 个字符", code=400)

    if ApiConfig.query.filter_by(api_name=api_name).first() is not None:
        return fail(f"数据源 '{api_name}' 配置已存在", code=400)

    base_url = (
        data.get("base_url").strip() if isinstance(data.get("base_url"), str) else ""
    )
    if not base_url or len(base_url) > 255:
        return fail("接口地址(base_url)不能为空且长度不能超过 255 个字符", code=400)
    if not (base_url.startswith("http://") or base_url.startswith("https://")):
        return fail("接口地址(base_url)必须以 http:// 或 https:// 开头", code=400)

    raw_api_key = data.get("api_key", "")
    if raw_api_key is None:
        raw_api_key = ""
    if not isinstance(raw_api_key, str) or len(raw_api_key) > 255:
        return fail("鉴权密钥(api_key)必须为不超过 255 个字符的字符串", code=400)
    api_key = raw_api_key.strip()

    pull_interval_sec = 60
    if (
        "pull_interval_sec" in data
        and data["pull_interval_sec"] is not None
        and str(data["pull_interval_sec"]).strip() != ""
    ):
        parsed_interval, interval_err = _parse_int(
            data["pull_interval_sec"], "拉取周期(pull_interval_sec)"
        )
        if interval_err or parsed_interval <= 0:
            return fail("拉取周期(pull_interval_sec)必须为大于 0 的整数", code=400)
        pull_interval_sec = parsed_interval

    connection_status = "NORMAL"
    if (
        "connection_status" in data
        and data["connection_status"] is not None
        and str(data["connection_status"]).strip() != ""
    ):
        connection_status = str(data["connection_status"]).strip().upper()
        if connection_status not in VALID_CONN_STATUS:
            return fail("连接状态仅支持 NORMAL 或 DISCONNECTED", code=400)

    source = ApiConfig(
        api_name=api_name,
        base_url=base_url,
        api_key=api_key,
        pull_interval_sec=pull_interval_sec,
        connection_status=connection_status,
    )

    try:
        db.session.add(source)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("数据源配置保存失败，请检查数据源名称唯一性及字段约束", code=400)

    return ok(source.to_dict(), msg="数据源配置创建成功")


@auth_sys_bp.route("/sources/<int:source_id>", methods=["PUT"])
@role_required("admin")
@audit_log("修改数据源配置")
def update_source(source_id: int):
    """修改外部数据源配置（仅 admin）。"""
    source = db.session.get(ApiConfig, source_id)
    if source is None:
        return fail("数据源配置不存在", code=404)

    data = _get_json_body()

    if "api_name" in data:
        new_name = (
            data["api_name"].strip() if isinstance(data["api_name"], str) else ""
        )
        if not new_name or len(new_name) > 50:
            return fail("数据源名称(api_name)不能为空且长度不能超过 50 个字符", code=400)
        existing = ApiConfig.query.filter(
            ApiConfig.api_name == new_name,
            ApiConfig.id != source.id,
        ).first()
        if existing is not None:
            return fail(f"数据源名称 '{new_name}' 已被占用", code=400)
        source.api_name = new_name

    if "base_url" in data:
        base_url = (
            data["base_url"].strip() if isinstance(data["base_url"], str) else ""
        )
        if not base_url or len(base_url) > 255:
            return fail("接口地址(base_url)不能为空且长度不能超过 255 个字符", code=400)
        if not (base_url.startswith("http://") or base_url.startswith("https://")):
            return fail("接口地址(base_url)必须以 http:// 或 https:// 开头", code=400)
        source.base_url = base_url

    if "api_key" in data and data["api_key"] is not None:
        if not isinstance(data["api_key"], str) or len(data["api_key"]) > 255:
            return fail("鉴权密钥(api_key)必须为不超过 255 个字符的字符串", code=400)
        incoming_key = data["api_key"].strip()
        masked_current = source.to_dict(mask_key=True)["api_key"]
        # 若前端回传的是脱敏占位值，则保留原密钥不被覆盖
        if incoming_key != masked_current:
            source.api_key = incoming_key

    if "pull_interval_sec" in data:
        parsed_interval, interval_err = _parse_int(
            data["pull_interval_sec"], "拉取周期(pull_interval_sec)"
        )
        if interval_err or parsed_interval <= 0:
            return fail("拉取周期(pull_interval_sec)必须为大于 0 的整数", code=400)
        source.pull_interval_sec = parsed_interval

    if (
        "connection_status" in data
        and data["connection_status"] is not None
        and str(data["connection_status"]).strip() != ""
    ):
        conn_status = str(data["connection_status"]).strip().upper()
        if conn_status not in VALID_CONN_STATUS:
            return fail("连接状态仅支持 NORMAL 或 DISCONNECTED", code=400)
        source.connection_status = conn_status

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("数据源配置更新失败，请检查数据源名称唯一性及字段约束", code=400)

    return ok(source.to_dict(), msg="数据源配置更新成功")


@auth_sys_bp.route("/sources/<int:source_id>/test", methods=["POST"])
@role_required("admin")
@audit_log("测试数据源连通性")
def test_source_connection(source_id: int):
    """对外部数据源发起真实 HTTP 连通性探活，更新状态并返回耗时与结果。"""
    source = db.session.get(ApiConfig, source_id)
    if source is None:
        return fail("数据源配置不存在", code=404)

    start_ts = time.perf_counter()
    is_connected = False
    http_status: Optional[int] = None
    error_detail: Optional[str] = None

    try:
        resp = requests.get(source.base_url, timeout=3)
        http_status = resp.status_code
        is_connected = 200 <= resp.status_code < 400
        if not is_connected:
            error_detail = f"目标接口返回异常状态码: HTTP {resp.status_code}"
    except requests.Timeout:
        error_detail = "接口连接超时（超过 3 秒未响应）"
        logger.warning("数据源 [%s] 连通性测试超时: %s", source.api_name, source.base_url)
    except requests.RequestException as exc:
        error_detail = f"接口请求失败: {str(exc)}"
        logger.warning(
            "数据源 [%s] 连通性测试失败 (%s): %s", source.api_name, source.base_url, exc
        )
    except Exception as exc:
        error_detail = f"连通性测试异常: {str(exc)}"
        logger.exception("数据源 [%s] 连通性测试出现未预期异常", source.api_name)

    elapsed_ms = round((time.perf_counter() - start_ts) * 1000, 2)
    source.connection_status = "NORMAL" if is_connected else "DISCONNECTED"
    source.last_sync_at = datetime.now()
    db.session.commit()

    source_dict = source.to_dict()
    return ok(
        data={
            "source": source_dict,
            "connected": is_connected,
            "connection_status": source.connection_status,
            "http_status": http_status,
            "latency_ms": elapsed_ms,
            "elapsed_ms": elapsed_ms,
            "last_sync_at": source_dict["last_sync_at"],
            "error": error_detail,
        },
        msg="数据源连通性测试成功" if is_connected else "数据源连通性测试失败，已标记为断连",
    )
