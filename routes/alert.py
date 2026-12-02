"""风险告警中心接口蓝图模块。

统一由 coordinator 以 `url_prefix="/api/v1/alerts"` 注册：
- GET  /api/v1/alerts                   获取告警列表（支持多维筛选、角色隔离、按风险等级与时间倒序及统计计数）
- POST /api/v1/alerts/<alert_id>/confirm 确认风险告警（支持 wh 越权隔离与数据库级原子防重更新）
"""

from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from flask import Blueprint, g, request
from sqlalchemy import case, or_
from sqlalchemy.orm import joinedload

from extensions import db
from models.business import AlertRule, RiskAlert
from models.monitor import Warehouse
from utils.decorators import audit_log, role_required
from utils.response import fail, ok

alert_bp = Blueprint("alert", __name__)

RISK_LEVEL_ALIAS = {
    "高": "高",
    "高风险": "高",
    "high": "高",
    "中": "中",
    "中风险": "中",
    "medium": "中",
    "mid": "中",
    "低": "低",
    "低风险": "低",
    "low": "低",
}

STATUS_ALIAS = {
    "PENDING": "PENDING",
    "待确认": "PENDING",
    "待处理": "PENDING",
    "CONFIRMED": "CONFIRMED",
    "已确认": "CONFIRMED",
    "已处理": "CONFIRMED",
}


def _normalize_risk_level(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned.lower() in ("all", "全部", "全部风险等级"):
        return None
    return RISK_LEVEL_ALIAS.get(cleaned.lower(), RISK_LEVEL_ALIAS.get(cleaned, cleaned))


def _normalize_status(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned.lower() in ("all", "全部", "全部处理状态", "全部状态"):
        return None
    return STATUS_ALIAS.get(cleaned.upper(), STATUS_ALIAS.get(cleaned, cleaned.upper()))


def _serialize_alert(alert: RiskAlert, now: Optional[datetime] = None) -> Dict[str, Any]:
    """序列化告警工单并补充编号、粮库名、规则名、处理人姓名及超时标记等友好字段。"""
    current_time = now or datetime.now()
    data = alert.to_dict()
    data["alert_code"] = f"AL{int(alert.id):06d}"
    data["warehouse_code"] = f"WH{int(alert.warehouse_id):04d}" if alert.warehouse_id is not None else None
    data["warehouse_name"] = alert.warehouse.name if alert.warehouse else None
    data["rule_name"] = alert.rule.rule_name if alert.rule else None
    data["category"] = alert.rule.category if alert.rule else None
    data["handler_name"] = (
        (alert.handler.real_name or alert.handler.username)
        if alert.handler
        else None
    )
    data["handler_username"] = alert.handler.username if alert.handler else None
    data["is_timeout"] = bool(
        alert.status == "PENDING"
        and alert.created_at is not None
        and alert.created_at <= current_time - timedelta(minutes=10)
    )
    return data


def _alert_matches_keyword(item: Dict[str, Any], keyword: str) -> bool:
    """仅检索主要相关字段：告警编号、粮库编号/名称、告警类型、规则名称及触发指标，支持不完整字段片段。"""
    tokens = [tok.strip().lower() for tok in keyword.split() if tok.strip()]
    if not tokens:
        return True
    haystack = " ".join(
        str(v)
        for v in (
            item.get("alert_code"),
            item.get("warehouse_code"),
            item.get("warehouse_name"),
            item.get("alert_type"),
            item.get("rule_name"),
            item.get("metric_value"),
        )
        if v
    ).lower()
    return all(tok in haystack for tok in tokens)


@alert_bp.route("", methods=["GET"], strict_slashes=False)
@role_required("admin", "dispatch", "wh")
def list_alerts():
    """查询风险告警列表，支持角色隔离、风险等级/状态/关键词/粮库筛选与统计汇总。"""
    role = getattr(g, "current_role", None)
    current_wh_id = getattr(g, "current_warehouse_id", None)

    scope_query = RiskAlert.query

    # wh 角色强制数据隔离，仅可查询所属粮库告警
    if role == "wh":
        if current_wh_id is None:
            return fail("当前粮库管理员未绑定有效粮库，无权查询告警", code=403)
        scope_query = scope_query.filter(RiskAlert.warehouse_id == int(current_wh_id))
    else:
        raw_wh_id = request.args.get("warehouse_id", "").strip()
        if raw_wh_id:
            try:
                wh_id = int(raw_wh_id)
            except ValueError:
                return fail("warehouse_id 参数必须为整数", code=400)
            scope_query = scope_query.filter(RiskAlert.warehouse_id == wh_id)

    # 基于当前可见数据范围计算统计计数
    scope_total = scope_query.count()
    pending_count = scope_query.filter(RiskAlert.status == "PENDING").count()
    confirmed_count = scope_query.filter(RiskAlert.status == "CONFIRMED").count()
    high_count = scope_query.filter(RiskAlert.risk_level == "高").count()
    medium_count = scope_query.filter(RiskAlert.risk_level == "中").count()
    low_count = scope_query.filter(RiskAlert.risk_level == "低").count()
    high_pending_count = scope_query.filter(
        RiskAlert.risk_level == "高",
        RiskAlert.status == "PENDING",
    ).count()

    # 构建明细检索条件
    query = scope_query.options(
        joinedload(RiskAlert.warehouse),
        joinedload(RiskAlert.rule),
        joinedload(RiskAlert.handler),
    )

    risk_level = _normalize_risk_level(request.args.get("risk_level"))
    if risk_level:
        query = query.filter(RiskAlert.risk_level == risk_level)

    status_val = _normalize_status(request.args.get("status"))
    if status_val:
        query = query.filter(RiskAlert.status == status_val)

    keyword = (request.args.get("keyword") or "").strip()

    # 排序：按风险等级（高 > 中 > 低）与创建时间倒序
    risk_priority = case(
        (RiskAlert.risk_level == "高", 1),
        (RiskAlert.risk_level == "中", 2),
        (RiskAlert.risk_level == "低", 3),
        else_=4,
    )
    alerts = query.order_by(
        risk_priority.asc(),
        RiskAlert.created_at.desc(),
        RiskAlert.id.desc(),
    ).all()

    now = datetime.now()
    items = [_serialize_alert(alert, now=now) for alert in alerts]
    if keyword:
        items = [item for item in items if _alert_matches_keyword(item, keyword)]

    stats = {
        "total": scope_total,
        "pending_count": pending_count,
        "confirmed_count": confirmed_count,
        "high_count": high_count,
        "medium_count": medium_count,
        "low_count": low_count,
        "high_pending_count": high_pending_count,
    }

    return ok(
        data={
            "items": items,
            "total": len(items),
            "pending_count": pending_count,
            "confirmed_count": confirmed_count,
            "high_count": high_count,
            "medium_count": medium_count,
            "low_count": low_count,
            "high_pending_count": high_pending_count,
            "stats": stats,
        }
    )


@alert_bp.route("/<int:alert_id>/confirm", methods=["POST"])
@role_required("dispatch", "wh")
@audit_log("确认风险告警")
def confirm_alert(alert_id: int):
    """确认风险告警工单（含 wh 粮库越权校验与单条原子条件更新防并发重复确认）。"""
    alert = db.session.get(RiskAlert, alert_id)
    if alert is None:
        return fail("告警记录不存在", code=404)

    role = getattr(g, "current_role", None)
    current_wh_id = getattr(g, "current_warehouse_id", None)
    if role == "wh":
        if current_wh_id is None or int(alert.warehouse_id) != int(current_wh_id):
            return fail("无权操作其他粮库的告警", code=403)

    body = request.get_json(silent=True)
    if body is None:
        body = {}
    elif not isinstance(body, dict):
        return fail("请求体格式必须为 JSON 对象", code=400)

    raw_remark = body.get("remark")
    remark = str(raw_remark).strip() if raw_remark is not None else ""
    if not remark:
        return fail("请填写告警处置方案或现场处理结果", code=400)
    if len(remark) > 500:
        return fail("处置内容不能超过 500 个字符", code=400)
    handler_id = getattr(g, "current_user_id", None)
    confirmed_at = datetime.now()

    # 单条原子条件更新，彻底防止并发重复确认
    updated_rows = (
        db.session.query(RiskAlert)
        .filter(
            RiskAlert.id == alert_id,
            RiskAlert.status == "PENDING",
        )
        .update(
            {
                RiskAlert.status: "CONFIRMED",
                RiskAlert.handler_id: handler_id,
                RiskAlert.remark: remark,
                RiskAlert.confirmed_at: confirmed_at,
            },
            synchronize_session=False,
        )
    )

    if updated_rows == 0:
        db.session.rollback()
        return fail("该告警已被处理，无需重复确认", code=400)

    db.session.commit()

    # 重新查询确认后的告警详情（包含关联粮库、规则及确认人）
    confirmed_alert = (
        RiskAlert.query.options(
            joinedload(RiskAlert.warehouse),
            joinedload(RiskAlert.rule),
            joinedload(RiskAlert.handler),
        )
        .filter(RiskAlert.id == alert_id)
        .first()
    )

    return ok(
        data=_serialize_alert(confirmed_alert) if confirmed_alert else {"id": alert_id, "status": "CONFIRMED"},
        msg="告警确认成功",
    )
