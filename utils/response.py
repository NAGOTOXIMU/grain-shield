from typing import Any, Optional, Tuple
from flask import Response, jsonify


def ok(
    data: Any = None,
    msg: str = "success",
    code: int = 200,
    http_status: int = 200,
) -> Tuple[Response, int]:
    """统一成功 JSON 响应格式：{"code": 200, "msg": "success", "data": ...}。"""
    payload = {
        "code": code,
        "msg": msg,
        "data": data,
    }
    return jsonify(payload), http_status


def fail(
    msg: str = "请求处理失败",
    code: int = 400,
    data: Any = None,
    http_status: Optional[int] = None,
) -> Tuple[Response, int]:
    """统一失败 JSON 响应格式：{"code": 4xx/5xx, "msg": "...", "data": ...}。"""
    status = http_status if http_status is not None else (
        code if 400 <= code <= 599 else 400
    )
    payload = {
        "code": code,
        "msg": msg,
        "data": data,
    }
    return jsonify(payload), status
