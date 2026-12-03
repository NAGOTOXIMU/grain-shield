import logging
import math
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import case, or_
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models.business import RiskAlert, TransferOrder, Vehicle
from models.monitor import GrainStock, Warehouse
from models.system import ApiConfig, AuditLog
from utils.cache import get as cache_get

logger = logging.getLogger(__name__)

VALID_TRANSFER_STATUSES = ("待执行", "运输中", "已完成", "已作废")
ALLOWED_STATUS_TRANSITIONS = {
    "待执行": {"待执行", "运输中"},
    "运输中": {"运输中", "已完成"},
}

LOG_TYPE_ALIASES: Dict[str, Set[str]] = {
    "": {"audit", "alert", "stock", "transfer"},
    "all": {"audit", "alert", "stock", "transfer"},
    "全部": {"audit", "alert", "stock", "transfer"},
    "audit": {"audit"},
    "操作": {"audit"},
    "操作日志": {"audit"},
    "审计": {"audit"},
    "审计日志": {"audit"},
    "alert": {"alert"},
    "告警": {"alert"},
    "告警日志": {"alert"},
    "风险告警": {"alert"},
    "stock": {"stock"},
    "库存": {"stock"},
    "库存日志": {"stock"},
    "库存记录": {"stock"},
    "transfer": {"transfer"},
    "调拨": {"transfer"},
    "调拨日志": {"transfer"},
    "调拨单": {"transfer"},
    "调拨记录": {"transfer"},
}


class TransferBusinessError(Exception):
    """业务执行与综合查询模块的统一业务异常，携带清晰中文提示与状态码。"""

    def __init__(self, message: str, code: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code


def _fmt_dt(dt: Optional[datetime]) -> Optional[str]:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _parse_int(value: Any, field_name: str, required: bool = True) -> Optional[int]:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise TransferBusinessError(f"缺少必填参数：{field_name}", code=400)
        return None
    if isinstance(value, bool):
        raise TransferBusinessError(f"{field_name}必须为有效整数", code=400)
    try:
        parsed = int(str(value).strip())
    except (ValueError, TypeError) as exc:
        raise TransferBusinessError(f"{field_name}必须为有效整数", code=400) from exc
    if parsed <= 0:
        raise TransferBusinessError(f"{field_name}必须为正整数", code=400)
    return parsed


def _parse_decimal(
    value: Any,
    field_name: str,
    allow_zero: bool = False,
    required: bool = True,
) -> Optional[Decimal]:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise TransferBusinessError(f"缺少必填参数：{field_name}", code=400)
        return None
    if isinstance(value, bool):
        raise TransferBusinessError(f"{field_name}必须为有效数字", code=400)
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise TransferBusinessError(f"{field_name}必须为有效数字", code=400) from exc

    if not dec.is_finite():
        raise TransferBusinessError(f"{field_name}不能为无穷大或非法数值", code=400)

    quantized = dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if allow_zero:
        if dec < Decimal("0"):
            raise TransferBusinessError(f"{field_name}不能小于0", code=400)
    else:
        if dec <= Decimal("0") or quantized <= Decimal("0"):
            raise TransferBusinessError(f"{field_name}必须大于0", code=400)
    return quantized


def _parse_datetime(
    raw: Optional[str],
    field_name: str,
    end_of_day_if_date: bool = False,
) -> Optional[datetime]:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None

    normalized = text.replace("T", " ")
    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y/%m/%d",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(normalized, fmt)
            if fmt in ("%Y-%m-%d", "%Y/%m/%d") and end_of_day_if_date:
                dt = dt.replace(hour=23, minute=59, second=59)
            return dt
        except ValueError:
            continue

    raise TransferBusinessError(
        f"{field_name}时间格式错误，请使用 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS",
        code=400,
    )


def _notify_stock_alert_engine(warehouse_id: int, stock_quantity: float) -> None:
    """库存变动后立即触发风险预警引擎评估该粮库全部分品种库存及库容使用率。"""
    try:
        from services.alert_engine import evaluate_warehouse_metrics

        stocks = GrainStock.query.filter_by(warehouse_id=warehouse_id).all()
        stock_payload = (
            [
                {"grain_type": s.grain_type, "quantity": float(s.quantity or 0)}
                for s in stocks
            ]
            if stocks
            else float(stock_quantity)
        )
        evaluate_warehouse_metrics(
            warehouse_id,
            {"stock": stock_payload},
            immediate=True,
        )
    except ImportError:
        pass
    except Exception as exc:
        logger.warning(
            "触发库存预警引擎评估失败 (warehouse_id=%s): %s", warehouse_id, exc
        )


def format_stock_item(
    stock: GrainStock,
    warehouse: Optional[Warehouse] = None,
    wh_total_qty: Optional[float] = None,
) -> Dict[str, Any]:
    """格式化单条库存记录，附带粮库名称、安全阈值预警标记及库容使用率。"""
    wh = warehouse or stock.warehouse
    qty = float(stock.quantity) if stock.quantity is not None else 0.0
    threshold = float(stock.safe_threshold) if stock.safe_threshold is not None else 0.0
    capacity = float(wh.capacity) if (wh and wh.capacity is not None) else 0.0
    is_below_safe = Decimal(str(stock.quantity or 0)) < Decimal(
        str(stock.safe_threshold or 0)
    )

    used_qty = wh_total_qty if wh_total_qty is not None else qty
    capacity_usage_rate = (
        round((used_qty / capacity) * 100.0, 2) if capacity > 0 else 0.0
    )
    is_item_over_cap = capacity > 0 and qty > capacity
    is_wh_over_cap = capacity_usage_rate > 100.0

    if is_below_safe and is_wh_over_cap:
        stock_status = "低于安全线 / 整仓超额"
    elif is_below_safe:
        stock_status = "低于安全线"
    elif is_item_over_cap:
        stock_status = "库容超额 (>100%)"
    elif is_wh_over_cap:
        stock_status = "整仓超额 (>100%)"
    else:
        stock_status = "正常"

    data = stock.to_dict()
    data.update(
        {
            "warehouse_name": wh.name if wh else "",
            "capacity": round(capacity, 2),
            "warehouse_total_quantity": round(used_qty, 2),
            "capacity_usage_rate": capacity_usage_rate,
            "is_below_safe": is_below_safe,
            "is_item_over_cap": is_item_over_cap,
            "is_wh_over_cap": is_wh_over_cap,
            "is_alert": is_below_safe or is_wh_over_cap,
            "stock_status": stock_status,
        }
    )
    return data


def format_transfer_order(order: TransferOrder) -> Dict[str, Any]:
    """格式化调拨单记录，补充调出/调入粮库名与地理坐标（供地图在途路线展示）、车辆信息与制单人。"""
    from_wh = order.from_warehouse
    to_wh = order.to_warehouse
    data = order.to_dict()
    data.update(
        {
            "batch_no": f"TR{int(order.id):06d}",
            "from_warehouse_code": f"WH{int(order.from_warehouse_id):04d}",
            "to_warehouse_code": f"WH{int(order.to_warehouse_id):04d}",
            "from_warehouse_name": from_wh.name if from_wh else "",
            "from_warehouse_address": from_wh.address if from_wh else "",
            "from_warehouse_lng": float(from_wh.lng) if (from_wh and from_wh.lng is not None) else None,
            "from_warehouse_lat": float(from_wh.lat) if (from_wh and from_wh.lat is not None) else None,
            "to_warehouse_name": to_wh.name if to_wh else "",
            "to_warehouse_address": to_wh.address if to_wh else "",
            "to_warehouse_lng": float(to_wh.lng) if (to_wh and to_wh.lng is not None) else None,
            "to_warehouse_lat": float(to_wh.lat) if (to_wh and to_wh.lat is not None) else None,
            "vehicle_plate": order.vehicle.plate_number if order.vehicle else None,
            "vehicle_status": order.vehicle.driving_status if order.vehicle else None,
            "creator_name": (
                (order.creator.real_name or order.creator.username)
                if order.creator
                else ""
            ),
        }
    )
    return data


def _build_env_trend(warehouses: List[Warehouse]) -> List[Dict[str, Any]]:
    """
    构造恰好 12 个时间点的温湿度平滑趋势数组：
    优先读取 utils.cache.get("dashboard:env_trend")，不足 12 个点时基于当前可见粮库平均温湿度向前平滑补齐。
    """
    temps = [float(w.current_temp) for w in warehouses if w.current_temp is not None]
    humids = [
        float(w.current_humidity) for w in warehouses if w.current_humidity is not None
    ]
    base_temp = round(sum(temps) / len(temps), 2) if temps else 22.5
    base_humidity = round(sum(humids) / len(humids), 2) if humids else 58.0

    cached_raw = cache_get("dashboard:env_trend")
    valid_points: List[Dict[str, Any]] = []
    if isinstance(cached_raw, list):
        for item in cached_raw:
            if not isinstance(item, dict):
                continue
            if "time" not in item or "avg_temp" not in item or "avg_humidity" not in item:
                continue
            try:
                t_val = round(float(item["avg_temp"]), 2)
                h_val = round(float(item["avg_humidity"]), 2)
                if not (math.isfinite(t_val) and math.isfinite(h_val)):
                    continue
                valid_points.append(
                    {
                        "time": str(item["time"]),
                        "avg_temp": t_val,
                        "avg_humidity": h_val,
                    }
                )
            except (ValueError, TypeError):
                continue

    if len(valid_points) >= 12:
        return valid_points[-12:]

    missing_count = 12 - len(valid_points)
    now = datetime.now()
    anchor_temp = valid_points[0]["avg_temp"] if valid_points else base_temp
    anchor_humidity = valid_points[0]["avg_humidity"] if valid_points else base_humidity

    padded_points: List[Dict[str, Any]] = []
    for idx in range(missing_count, 0, -1):
        point_time = now - timedelta(minutes=idx * 5)
        phase = idx * 0.55
        smooth_temp = round(
            max(-40.0, min(80.0, anchor_temp + math.sin(phase) * 0.45 - idx * 0.04)),
            2,
        )
        smooth_humidity = round(
            max(0.0, min(100.0, anchor_humidity + math.cos(phase) * 1.1 - idx * 0.08)),
            2,
        )
        padded_points.append(
            {
                "time": point_time.strftime("%H:%M:%S"),
                "avg_temp": smooth_temp,
                "avg_humidity": smooth_humidity,
            }
        )

    return (padded_points + valid_points)[-12:]


def get_dashboard_overview(
    role: str, current_warehouse_id: Optional[int]
) -> Dict[str, Any]:
    """聚合首页综合监控看板数据，按角色严格执行粮库级数据隔离。"""
    is_wh = role == "wh"

    # 1. 粮库列表
    wh_query = Warehouse.query.filter(Warehouse.is_active.is_(True)).order_by(
        Warehouse.id.asc()
    )
    if is_wh:
        if current_warehouse_id is None:
            warehouses: List[Warehouse] = []
        else:
            warehouses = wh_query.filter(Warehouse.id == current_warehouse_id).all()
    else:
        warehouses = wh_query.all()

    wh_map = {w.id: w for w in warehouses}
    warehouse_count = len(warehouses)
    normal_warehouse_count = sum(1 for w in warehouses if w.status == "NORMAL")

    # 2. 库存列表与总量统计
    stock_query = (
        GrainStock.query.join(Warehouse, GrainStock.warehouse_id == Warehouse.id)
        .filter(Warehouse.is_active.is_(True))
        .order_by(
            GrainStock.warehouse_id.asc(), GrainStock.id.asc()
        )
    )
    if is_wh:
        if current_warehouse_id is None:
            stocks: List[GrainStock] = []
        else:
            stocks = stock_query.filter(
                GrainStock.warehouse_id == current_warehouse_id
            ).all()
    else:
        stocks = stock_query.all()

    wh_stock_sum: Dict[int, float] = {}
    for st in stocks:
        wh_stock_sum[st.warehouse_id] = wh_stock_sum.get(st.warehouse_id, 0.0) + float(
            st.quantity or 0
        )

    total_stock = round(sum(wh_stock_sum.values()), 2)
    stock_overview = [
        format_stock_item(
            st,
            warehouse=wh_map.get(st.warehouse_id),
            wh_total_qty=wh_stock_sum.get(st.warehouse_id, 0.0),
        )
        for st in stocks
    ]

    # 3. 未确认风险告警统计与最新列表
    risk_rank = case(
        (RiskAlert.risk_level == "高", 1),
        (RiskAlert.risk_level == "中", 2),
        (RiskAlert.risk_level == "低", 3),
        else_=4,
    )
    alert_query = (
        RiskAlert.query.join(Warehouse, RiskAlert.warehouse_id == Warehouse.id)
        .filter(RiskAlert.status == "PENDING", Warehouse.is_active.is_(True))
    )
    if is_wh:
        if current_warehouse_id is None:
            pending_alerts: List[RiskAlert] = []
        else:
            pending_alerts = (
                alert_query.filter(RiskAlert.warehouse_id == current_warehouse_id)
                .order_by(risk_rank.asc(), RiskAlert.created_at.desc(), RiskAlert.id.desc())
                .all()
            )
    else:
        pending_alerts = (
            alert_query.order_by(
                risk_rank.asc(), RiskAlert.created_at.desc(), RiskAlert.id.desc()
            ).all()
        )

    pending_alert_count = len(pending_alerts)
    high_risk_alert_count = sum(1 for a in pending_alerts if a.risk_level == "高")

    latest_alerts: List[Dict[str, Any]] = []
    for alert in pending_alerts[:20]:
        item = alert.to_dict()
        wh_obj = wh_map.get(alert.warehouse_id) or alert.warehouse
        item["warehouse_name"] = wh_obj.name if wh_obj else ""
        item["rule_name"] = alert.rule.rule_name if alert.rule else ""
        latest_alerts.append(item)

    # 4. 在途/任务中车辆统计
    if is_wh:
        if current_warehouse_id is None:
            active_vehicle_count = 0
        else:
            active_orders = TransferOrder.query.filter(
                TransferOrder.status.in_(("待执行", "运输中")),
                or_(
                    TransferOrder.from_warehouse_id == current_warehouse_id,
                    TransferOrder.to_warehouse_id == current_warehouse_id,
                ),
            ).all()
            order_ids = {o.id for o in active_orders}
            bound_vehicle_ids = {o.vehicle_id for o in active_orders if o.vehicle_id}
            if order_ids or bound_vehicle_ids:
                filters = []
                if order_ids:
                    filters.append(Vehicle.order_id.in_(order_ids))
                if bound_vehicle_ids:
                    filters.append(Vehicle.id.in_(bound_vehicle_ids))
                active_vehicle_count = Vehicle.query.filter(or_(*filters)).count()
            else:
                active_vehicle_count = 0
    else:
        active_vehicle_count = Vehicle.query.filter(
            or_(Vehicle.driving_status != "空闲", Vehicle.order_id.isnot(None))
        ).count()

    # 5. 最近 12 个时间点温湿度趋势
    env_trend = _build_env_trend(warehouses)

    # 6. 多源数据接入状态与全局健康度
    api_configs = ApiConfig.query.order_by(ApiConfig.id.asc()).all()
    sources = [cfg.to_dict() for cfg in api_configs]
    has_disconnected = any(cfg.connection_status == "DISCONNECTED" for cfg in api_configs)
    data_source_health = "DEGRADED" if has_disconnected else "NORMAL"

    return {
        "stats": {
            "warehouse_count": warehouse_count,
            "normal_warehouse_count": normal_warehouse_count,
            "total_stock": total_stock,
            "pending_alert_count": pending_alert_count,
            "high_risk_alert_count": high_risk_alert_count,
            "active_vehicle_count": active_vehicle_count,
        },
        "env_trend": env_trend,
        "latest_alerts": latest_alerts,
        "stock_overview": stock_overview,
        "sources": sources,
        "data_source_health": data_source_health,
    }


def _normalize_transport_mode(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text or text in ("自动", "自动匹配", "auto"):
        return "自动匹配"
    alias = {
        "铁路": "铁路",
        "货运铁路": "铁路",
        "海运": "海运",
        "水运": "海运",
        "公路": "公路",
        "高级国道": "公路",
        "国道": "公路",
    }
    if text in alias:
        return alias[text]
    raise TransferBusinessError("运输方式仅支持：自动匹配 / 铁路 / 海运 / 公路", code=400)


def list_transfer_orders(
    role: str,
    current_warehouse_id: Optional[int],
    status: Optional[str] = None,
    warehouse_id: Optional[Any] = None,
    grain_type: Optional[str] = None,
    keyword: Optional[str] = None,
    transport_mode: Optional[str] = None,
    direction: Optional[str] = None,
    from_warehouse_id: Optional[Any] = None,
    to_warehouse_id: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """查询粮食调拨单列表，wh 角色强制隔离为仅涉及本仓的调拨单，支持运输方式、起止方向与城市路线检索。"""
    import re

    query = TransferOrder.query

    if role == "wh":
        if current_warehouse_id is None:
            return []
        if direction == "out":
            query = query.filter(TransferOrder.from_warehouse_id == current_warehouse_id)
        elif direction == "in":
            query = query.filter(TransferOrder.to_warehouse_id == current_warehouse_id)
        else:
            query = query.filter(
                or_(
                    TransferOrder.from_warehouse_id == current_warehouse_id,
                    TransferOrder.to_warehouse_id == current_warehouse_id,
                )
            )
        if warehouse_id is not None and str(warehouse_id).strip():
            req_wh_id = _parse_int(warehouse_id, "warehouse_id")
            if req_wh_id != current_warehouse_id:
                return []
    elif warehouse_id is not None and str(warehouse_id).strip():
        req_wh_id = _parse_int(warehouse_id, "warehouse_id")
        if direction == "out":
            query = query.filter(TransferOrder.from_warehouse_id == req_wh_id)
        elif direction == "in":
            query = query.filter(TransferOrder.to_warehouse_id == req_wh_id)
        else:
            query = query.filter(
                or_(
                    TransferOrder.from_warehouse_id == req_wh_id,
                    TransferOrder.to_warehouse_id == req_wh_id,
                )
            )

    if from_warehouse_id is not None and str(from_warehouse_id).strip():
        query = query.filter(
            TransferOrder.from_warehouse_id == _parse_int(from_warehouse_id, "from_warehouse_id")
        )
    if to_warehouse_id is not None and str(to_warehouse_id).strip():
        query = query.filter(
            TransferOrder.to_warehouse_id == _parse_int(to_warehouse_id, "to_warehouse_id")
        )

    if status and str(status).strip():
        query = query.filter(TransferOrder.status == str(status).strip())

    if grain_type and str(grain_type).strip():
        query = query.filter(TransferOrder.grain_type == str(grain_type).strip())

    if transport_mode and str(transport_mode).strip():
        norm_tm = _normalize_transport_mode(transport_mode)
        query = query.filter(TransferOrder.transport_mode == norm_tm)

    orders = query.order_by(TransferOrder.created_at.desc(), TransferOrder.id.desc()).all()
    formatted = [format_transfer_order(o) for o in orders]

    if keyword and str(keyword).strip():
        kw_tokens = [
            tok.strip().lower()
            for tok in re.split(r"[\s,，/]+|->|→|到|至|-", str(keyword).strip())
            if tok.strip()
        ]
        # 检索批次号、起止粮库名/编号/地址、粮食品种、运输方式、车牌号
        formatted = [
            item
            for item in formatted
            if all(
                tok
                in " ".join(
                    str(v)
                    for v in (
                        item.get("batch_no"),
                        item.get("from_warehouse_code"),
                        item.get("to_warehouse_code"),
                        item.get("from_warehouse_name"),
                        item.get("to_warehouse_name"),
                        item.get("from_warehouse_address"),
                        item.get("to_warehouse_address"),
                        item.get("grain_type"),
                        item.get("transport_mode"),
                        item.get("vehicle_plate"),
                    )
                    if v
                ).lower()
                for tok in kw_tokens
            )
        ]

    return formatted


def create_transfer_order(
    from_warehouse_id: Any,
    to_warehouse_id: Any,
    grain_type: Any,
    quantity: Any,
    creator_id: int,
    vehicle_id: Any = None,
    transport_mode: Optional[str] = None,
    role: str = "admin",
    current_warehouse_id: Optional[int] = None,
    commit: bool = True,
) -> Dict[str, Any]:
    """
    创建应急调拨单（含事务与行级悲观锁防超卖）：
    1. 校验数量 > 0、调出/调入粮库不同且均存在；
    2. wh 角色必须满足调出或调入粮库为本管辖粮库；
    3. 事务内使用 SELECT ... FOR UPDATE 锁定调出库存行，校验库存充足并扣减；
    4. 创建待执行调拨单并按需绑定承运车辆。
    """
    from_wh_id = _parse_int(from_warehouse_id, "调出粮库ID")
    to_wh_id = _parse_int(to_warehouse_id, "调入粮库ID")

    if grain_type is None or not str(grain_type).strip():
        raise TransferBusinessError("缺少必填参数：粮食品种", code=400)
    grain_type_str = str(grain_type).strip()
    if len(grain_type_str) > 50:
        raise TransferBusinessError("粮食品种长度不能超过50个字符", code=400)

    qty = _parse_decimal(quantity, "调拨数量", allow_zero=False)
    assert qty is not None

    if from_wh_id == to_wh_id:
        raise TransferBusinessError("调出粮库与调入粮库不能相同", code=400)

    if role == "wh":
        if current_warehouse_id is None or (
            from_wh_id != current_warehouse_id and to_wh_id != current_warehouse_id
        ):
            raise TransferBusinessError(
                "仓管员仅能申请涉及本管辖粮库的调拨单", code=403
            )

    parsed_vehicle_id = _parse_int(vehicle_id, "车辆ID", required=False)
    norm_transport_mode = _normalize_transport_mode(transport_mode)

    from_wh = db.session.get(Warehouse, from_wh_id)
    if from_wh is None or not from_wh.is_active:
        raise TransferBusinessError("调出粮库不存在", code=400)
    to_wh = db.session.get(Warehouse, to_wh_id)
    if to_wh is None or not to_wh.is_active:
        raise TransferBusinessError("调入粮库不存在", code=400)

    try:
        # 悲观锁锁定调出粮库对应品种库存行，防止并发超卖
        stock = (
            db.session.query(GrainStock)
            .filter_by(warehouse_id=from_wh_id, grain_type=grain_type_str)
            .with_for_update()
            .first()
        )
        if stock is None:
            db.session.rollback()
            raise TransferBusinessError(
                f"库存不足，调出粮库「{from_wh.name}」暂无「{grain_type_str}」库存记录",
                code=400,
            )

        available = Decimal(str(stock.quantity))
        if available < qty:
            db.session.rollback()
            raise TransferBusinessError(
                f"库存不足，当前可用库存为 {available:.2f} 吨", code=400
            )

        vehicle: Optional[Vehicle] = None
        if parsed_vehicle_id is not None:
            vehicle = (
                db.session.query(Vehicle)
                .filter_by(id=parsed_vehicle_id)
                .with_for_update()
                .first()
            )
            if vehicle is None:
                db.session.rollback()
                raise TransferBusinessError("指定的运输车辆不存在", code=400)
            if vehicle.order_id is not None:
                db.session.rollback()
                raise TransferBusinessError(
                    f"车辆「{vehicle.plate_number}」已绑定其他调拨单，请选择空闲车辆",
                    code=400,
                )

        # 扣减调出粮库库存并落库调拨单
        now = datetime.now()
        stock.quantity = (available - qty).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        stock.updated_at = now

        order = TransferOrder(
            from_warehouse_id=from_wh_id,
            to_warehouse_id=to_wh_id,
            grain_type=grain_type_str,
            quantity=qty,
            vehicle_id=vehicle.id if vehicle else None,
            status="待执行",
            transport_mode=norm_transport_mode,
            creator_id=creator_id,
            created_at=now,
        )
        db.session.add(order)
        db.session.flush()

        if vehicle is not None:
            vehicle.order_id = order.id
            if vehicle.driving_status == "空闲":
                vehicle.driving_status = "停靠"
            vehicle.updated_at = now

        if commit:
            db.session.commit()
        else:
            db.session.flush()
    except TransferBusinessError:
        db.session.rollback()
        raise
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("创建调拨单事务失败: %s", exc)
        raise TransferBusinessError("创建调拨单失败，请稍后重试", code=500) from exc

    if commit:
        _notify_stock_alert_engine(from_wh_id, float(stock.quantity))

    result = format_transfer_order(order)
    result["remaining_from_stock"] = float(stock.quantity)
    return result


def update_transfer_order(
    order_id: int,
    data: Dict[str, Any],
    role: str = "admin",
    current_warehouse_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    修改调拨单状态或承运车辆：
    - 禁止修改已完成/已作废订单；
    - 支持状态流转（待执行 -> 运输中 -> 已完成）；
    - 当流转为「已完成」时，在事务内给调入粮库对应品种库存入账（无记录则新建）并释放车辆。
    """
    if not isinstance(data, dict):
        raise TransferBusinessError("请求体必须为有效 JSON 对象", code=400)

    has_status = "status" in data and data.get("status") is not None
    has_vehicle = "vehicle_id" in data
    if not has_status and not has_vehicle:
        raise TransferBusinessError("请提供要修改的字段（status 或 vehicle_id）", code=400)

    try:
        order = (
            db.session.query(TransferOrder)
            .filter_by(id=order_id)
            .with_for_update()
            .first()
        )
        if order is None:
            db.session.rollback()
            raise TransferBusinessError("调拨单不存在", code=404)

        if role == "wh" and current_warehouse_id not in (
            order.from_warehouse_id,
            order.to_warehouse_id,
        ):
            db.session.rollback()
            raise TransferBusinessError("无权操作其他粮库的调拨单", code=403)

        if order.status in ("已完成", "已作废"):
            db.session.rollback()
            raise TransferBusinessError(
                f"调拨单已处于「{order.status}」状态，不允许修改", code=400
            )

        now = datetime.now()
        new_status = order.status
        if has_status:
            new_status = str(data.get("status")).strip()
            if new_status == "已作废":
                db.session.rollback()
                raise TransferBusinessError(
                    "作废调拨单请调用作废接口（POST /transfers/<id>/cancel）以执行库存回补",
                    code=400,
                )
            if new_status not in ("待执行", "运输中", "已完成"):
                db.session.rollback()
                raise TransferBusinessError(
                    "无效的调拨单状态，仅支持：待执行、运输中、已完成", code=400
                )
            allowed_next = ALLOWED_STATUS_TRANSITIONS.get(order.status, set())
            if new_status not in allowed_next:
                db.session.rollback()
                raise TransferBusinessError(
                    f"不允许将调拨单状态从「{order.status}」变更为「{new_status}」",
                    code=400,
                )

        if new_status != order.status:
            # 精细化角色流转控制：
            # 1) 发车 (待执行 -> 运输中)：仅允许调出粮库对应粮库管理员执行
            if new_status == "运输中":
                if role != "wh" or current_warehouse_id != order.from_warehouse_id:
                    db.session.rollback()
                    raise TransferBusinessError(
                        "发车操作必须由调出粮库对应的粮库管理员执行",
                        code=403,
                    )
            # 2) 签收完成 (运输中 -> 已完成)：允许调入粮库对应粮库管理员或全局调度员执行
            elif new_status == "已完成":
                if role == "wh" and current_warehouse_id != order.to_warehouse_id:
                    db.session.rollback()
                    raise TransferBusinessError(
                        "签收完成仅限调入粮库负责人或全局调度员执行",
                        code=403,
                    )
                if role not in ("dispatch", "wh"):
                    db.session.rollback()
                    raise TransferBusinessError("当前角色无权签收完成调拨单", code=403)
        elif has_vehicle and role == "wh" and current_warehouse_id != order.from_warehouse_id:
            db.session.rollback()
            raise TransferBusinessError("仅调出粮库负责人或全局调度员可维护承运车辆", code=403)

        # 处理车辆变更（在订单未完成前）
        if has_vehicle:
            raw_vid = data.get("vehicle_id")
            new_vehicle_id = _parse_int(raw_vid, "车辆ID", required=False)
            if new_vehicle_id != order.vehicle_id:
                if order.vehicle_id is not None:
                    old_vehicle = (
                        db.session.query(Vehicle)
                        .filter_by(id=order.vehicle_id)
                        .with_for_update()
                        .first()
                    )
                    if old_vehicle is not None and old_vehicle.order_id == order.id:
                        old_vehicle.order_id = None
                        old_vehicle.driving_status = "空闲"
                        old_vehicle.updated_at = now

                if new_vehicle_id is not None:
                    new_vehicle = (
                        db.session.query(Vehicle)
                        .filter_by(id=new_vehicle_id)
                        .with_for_update()
                        .first()
                    )
                    if new_vehicle is None:
                        db.session.rollback()
                        raise TransferBusinessError("指定的运输车辆不存在", code=400)
                    if new_vehicle.order_id not in (None, order.id):
                        db.session.rollback()
                        raise TransferBusinessError(
                            f"车辆「{new_vehicle.plate_number}」已绑定其他调拨单",
                            code=400,
                        )
                    order.vehicle_id = new_vehicle.id
                    if new_status != "已完成":
                        new_vehicle.order_id = order.id
                        new_vehicle.driving_status = (
                            "行驶中" if new_status == "运输中" else "停靠"
                        )
                        new_vehicle.updated_at = now
                else:
                    order.vehicle_id = None

        dest_stock_qty: Optional[float] = None

        if new_status != order.status:
            order.status = new_status
            if new_status == "运输中":
                if order.vehicle_id is not None:
                    vehicle = (
                        db.session.query(Vehicle)
                        .filter_by(id=order.vehicle_id)
                        .with_for_update()
                        .first()
                    )
                    if vehicle is not None:
                        vehicle.order_id = order.id
                        vehicle.driving_status = "行驶中"
                        vehicle.updated_at = now

            elif new_status == "已完成":
                # 事务内给调入粮库对应品种库存入账
                dest_stock = (
                    db.session.query(GrainStock)
                    .filter_by(
                        warehouse_id=order.to_warehouse_id,
                        grain_type=order.grain_type,
                    )
                    .with_for_update()
                    .first()
                )
                order_qty = Decimal(str(order.quantity))
                if dest_stock is None:
                    dest_stock = GrainStock(
                        warehouse_id=order.to_warehouse_id,
                        grain_type=order.grain_type,
                        quantity=order_qty,
                        safe_threshold=Decimal("0.00"),
                        updated_at=now,
                    )
                    db.session.add(dest_stock)
                else:
                    dest_stock.quantity = (
                        Decimal(str(dest_stock.quantity)) + order_qty
                    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    dest_stock.updated_at = now
                dest_stock_qty = float(dest_stock.quantity)

                # 释放承运车辆
                bound_vehicles = (
                    db.session.query(Vehicle)
                    .filter(
                        or_(
                            Vehicle.order_id == order.id,
                            Vehicle.id == order.vehicle_id,
                        )
                        if order.vehicle_id is not None
                        else (Vehicle.order_id == order.id)
                    )
                    .with_for_update()
                    .all()
                )
                for v in bound_vehicles:
                    if v.order_id == order.id or v.id == order.vehicle_id:
                        v.order_id = None
                        v.driving_status = "空闲"
                        v.updated_at = now

        db.session.commit()
    except TransferBusinessError:
        db.session.rollback()
        raise
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("更新调拨单事务失败 (order_id=%s): %s", order_id, exc)
        raise TransferBusinessError("更新调拨单失败，请稍后重试", code=500) from exc

    result = format_transfer_order(order)
    if dest_stock_qty is not None:
        result["to_warehouse_stock"] = dest_stock_qty
        _notify_stock_alert_engine(order.to_warehouse_id, dest_stock_qty)
    return result


def cancel_transfer_order(
    order_id: int,
    role: str = "admin",
    current_warehouse_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    作废调拨单并自动回补调出粮库库存（事务内悲观锁防并发）：
    - 锁定调拨单与调出粮库对应库存行；
    - 已作废或已完成订单拒绝作废返回 400；
    - 订单置为「已作废」，补回调出库存，释放绑定车辆（order_id=None, driving_status='空闲'）。
    """
    try:
        order = (
            db.session.query(TransferOrder)
            .filter_by(id=order_id)
            .with_for_update()
            .first()
        )
        if order is None:
            db.session.rollback()
            raise TransferBusinessError("调拨单不存在", code=404)

        if role == "wh" and current_warehouse_id not in (
            order.from_warehouse_id,
            order.to_warehouse_id,
        ):
            db.session.rollback()
            raise TransferBusinessError("无权作废其他粮库的调拨单", code=403)

        if order.status in ("已作废", "已完成"):
            db.session.rollback()
            raise TransferBusinessError(
                f"调拨单已处于「{order.status}」状态，无法作废", code=400
            )
        if order.status == "运输中":
            db.session.rollback()
            raise TransferBusinessError(
                "调拨单已发车，不能直接作废；请通过反向调拨单冲销库存变动",
                code=400,
            )

        now = datetime.now()
        stock = (
            db.session.query(GrainStock)
            .filter_by(
                warehouse_id=order.from_warehouse_id,
                grain_type=order.grain_type,
            )
            .with_for_update()
            .first()
        )
        order_qty = Decimal(str(order.quantity))
        if stock is None:
            stock = GrainStock(
                warehouse_id=order.from_warehouse_id,
                grain_type=order.grain_type,
                quantity=order_qty,
                safe_threshold=Decimal("0.00"),
                updated_at=now,
            )
            db.session.add(stock)
        else:
            stock.quantity = (Decimal(str(stock.quantity)) + order_qty).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            stock.updated_at = now

        order.status = "已作废"

        # 释放绑定车辆
        vehicle_filter = (
            or_(Vehicle.order_id == order.id, Vehicle.id == order.vehicle_id)
            if order.vehicle_id is not None
            else (Vehicle.order_id == order.id)
        )
        bound_vehicles = (
            db.session.query(Vehicle).filter(vehicle_filter).with_for_update().all()
        )
        for vehicle in bound_vehicles:
            vehicle.order_id = None
            vehicle.driving_status = "空闲"
            vehicle.updated_at = now

        db.session.commit()
    except TransferBusinessError:
        db.session.rollback()
        raise
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("作废调拨单事务失败 (order_id=%s): %s", order_id, exc)
        raise TransferBusinessError("作废调拨单失败，请稍后重试", code=500) from exc

    result = format_transfer_order(order)
    result["restored_quantity"] = float(order_qty)
    result["current_from_stock"] = float(stock.quantity)
    return result


def query_unified_logs(
    role: str,
    current_warehouse_id: Optional[int],
    current_user_id: Optional[int] = None,
    current_username: Optional[str] = None,
    log_type: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    keyword: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    综合日志检索：统一归集操作审计日志、告警日志、库存变动与调拨记录。
    标准返回字段：id, log_type, operator, action, target, result, created_at（按 created_at 倒序）。
    """
    type_key = (log_type or "").strip().lower()
    categories = LOG_TYPE_ALIASES.get(type_key)
    if categories is None:
        raise TransferBusinessError(
            "不支持的日志类型参数，可选：all/audit/alert/stock/transfer", code=400
        )

    start_dt = _parse_datetime(start_time, "start_time", end_of_day_if_date=False)
    end_dt = _parse_datetime(end_time, "end_time", end_of_day_if_date=True)
    if start_dt and end_dt and start_dt > end_dt:
        raise TransferBusinessError("开始时间不能晚于结束时间", code=400)

    is_wh = role == "wh"
    records: List[Tuple[datetime, Dict[str, Any]]] = []

    # 1. 操作审计日志 (t_audit_log)
    if "audit" in categories:
        q = AuditLog.query
        if is_wh:
            wh_filters = []
            if current_user_id is not None:
                wh_filters.append(AuditLog.user_id == current_user_id)
            if current_username:
                wh_filters.append(AuditLog.username == current_username)
            if wh_filters:
                q = q.filter(or_(*wh_filters))
            else:
                q = q.filter(False)
        if start_dt:
            q = q.filter(AuditLog.created_at >= start_dt)
        if end_dt:
            q = q.filter(AuditLog.created_at <= end_dt)

        for row in q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).all():
            dt = row.created_at or datetime.min
            records.append(
                (
                    dt,
                    {
                        "id": f"audit-{row.id}",
                        "log_type": "操作日志",
                        "operator": row.username or "系统",
                        "action": row.action or "",
                        "target": row.endpoint or "",
                        "result": row.result or "",
                        "created_at": _fmt_dt(row.created_at),
                    },
                )
            )

    # 2. 风险告警记录 (t_risk_alert)
    if "alert" in categories:
        q = RiskAlert.query
        if is_wh:
            if current_warehouse_id is None:
                q = q.filter(False)
            else:
                q = q.filter(RiskAlert.warehouse_id == current_warehouse_id)
        if start_dt:
            q = q.filter(RiskAlert.created_at >= start_dt)
        if end_dt:
            q = q.filter(RiskAlert.created_at <= end_dt)

        for row in q.order_by(RiskAlert.created_at.desc(), RiskAlert.id.desc()).all():
            dt = row.created_at or datetime.min
            wh_name = row.warehouse.name if row.warehouse else f"粮库#{row.warehouse_id}"
            operator = (
                (row.handler.real_name or row.handler.username)
                if row.handler
                else "预警引擎"
            )
            result_parts = [f"状态:{row.status}", f"指标:{row.metric_value}"]
            if row.remark:
                result_parts.append(f"备注:{row.remark}")
            records.append(
                (
                    dt,
                    {
                        "id": f"alert-{row.id}",
                        "log_type": "告警",
                        "operator": operator,
                        "action": f"{row.risk_level}风险告警：{row.alert_type}",
                        "target": wh_name,
                        "result": " | ".join(result_parts),
                        "created_at": _fmt_dt(row.created_at),
                    },
                )
            )

    # 3. 库存记录 (t_grain_stock)
    if "stock" in categories:
        q = GrainStock.query
        if is_wh:
            if current_warehouse_id is None:
                q = q.filter(False)
            else:
                q = q.filter(GrainStock.warehouse_id == current_warehouse_id)
        if start_dt:
            q = q.filter(GrainStock.updated_at >= start_dt)
        if end_dt:
            q = q.filter(GrainStock.updated_at <= end_dt)

        for row in q.order_by(GrainStock.updated_at.desc(), GrainStock.id.desc()).all():
            dt = row.updated_at or datetime.min
            wh_name = row.warehouse.name if row.warehouse else f"粮库#{row.warehouse_id}"
            operator = row.warehouse.manager_name if row.warehouse else "仓管系统"
            qty_val = Decimal(str(row.quantity or 0))
            safe_val = Decimal(str(row.safe_threshold or 0))
            status_label = "低于安全线" if qty_val < safe_val else "正常"
            records.append(
                (
                    dt,
                    {
                        "id": f"stock-{row.id}",
                        "log_type": "库存",
                        "operator": operator,
                        "action": f"库存更新({row.grain_type})",
                        "target": f"{wh_name} - {row.grain_type}",
                        "result": f"当前库存:{qty_val:.2f}吨 / 安全线:{safe_val:.2f}吨 ({status_label})",
                        "created_at": _fmt_dt(row.updated_at),
                    },
                )
            )

    # 4. 应急调拨记录 (t_transfer_order)
    if "transfer" in categories:
        q = TransferOrder.query
        if is_wh:
            if current_warehouse_id is None:
                q = q.filter(False)
            else:
                q = q.filter(
                    or_(
                        TransferOrder.from_warehouse_id == current_warehouse_id,
                        TransferOrder.to_warehouse_id == current_warehouse_id,
                    )
                )
        if start_dt:
            q = q.filter(TransferOrder.created_at >= start_dt)
        if end_dt:
            q = q.filter(TransferOrder.created_at <= end_dt)

        for row in q.order_by(
            TransferOrder.created_at.desc(), TransferOrder.id.desc()
        ).all():
            dt = row.created_at or datetime.min
            from_name = (
                row.from_warehouse.name
                if row.from_warehouse
                else f"粮库#{row.from_warehouse_id}"
            )
            to_name = (
                row.to_warehouse.name
                if row.to_warehouse
                else f"粮库#{row.to_warehouse_id}"
            )
            operator = (
                (row.creator.real_name or row.creator.username)
                if row.creator
                else f"用户#{row.creator_id}"
            )
            result_text = f"状态:{row.status}"
            if row.vehicle:
                result_text += f" | 车辆:{row.vehicle.plate_number}"
            records.append(
                (
                    dt,
                    {
                        "id": f"transfer-{row.id}",
                        "log_type": "调拨",
                        "operator": operator,
                        "action": f"应急调拨({row.grain_type} {Decimal(str(row.quantity)):.2f}吨)",
                        "target": f"{from_name} -> {to_name}",
                        "result": result_text,
                        "created_at": _fmt_dt(row.created_at),
                    },
                )
            )

    # 关键字过滤
    if keyword and str(keyword).strip():
        kw = str(keyword).strip().lower()
        records = [
            (dt, item)
            for dt, item in records
            if (
                kw in str(item["id"]).lower()
                or kw in str(item["log_type"]).lower()
                or kw in str(item["operator"]).lower()
                or kw in str(item["action"]).lower()
                or kw in str(item["target"]).lower()
                or kw in str(item["result"]).lower()
            )
        ]

    # 按时间倒序排列
    records.sort(key=lambda pair: (pair[0], pair[1]["id"]), reverse=True)
    return [item for _, item in records]
