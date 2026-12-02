"""风险预警引擎服务模块。

职责：
1. 维护启用告警规则的缓存读取与主动刷新（共享缓存键 `alert_rules:enabled`）；
2. 对单粮库实时指标执行规则匹配、连续超标防抖（`debounce:{warehouse_id}:{rule_id}`）
   与 10 分钟静默抑制（`suppress:{warehouse_id}:{rule_id}`），命中后生成告警工单并联动更新粮库状态；
3. 供 APScheduler 定时扫描超时未确认告警并刷新提醒时间戳。
"""

import logging
import math
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import or_

from extensions import db
from models.business import AlertRule, RiskAlert
from models.monitor import Warehouse
from utils.cache import cache

logger = logging.getLogger(__name__)

# 缓存 Key 与 TTL 契约常量
ENABLED_RULES_CACHE_KEY = "alert_rules:enabled"
ENABLED_RULES_CACHE_TTL = 3600
DEBOUNCE_CACHE_TTL = 3600
SUPPRESS_CACHE_TTL = 600

SUPPORTED_CATEGORIES = {"temp", "humidity", "stock", "weather", "road"}


def _to_decimal(value: Any) -> Optional[Decimal]:
    """将输入值安全转换为有限的 Decimal 数值，非法值返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    try:
        numeric = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(numeric):
        return None
    try:
        return Decimal(str(value).strip()) if isinstance(value, str) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        try:
            return Decimal(str(numeric))
        except (InvalidOperation, ValueError, TypeError):
            return None


def _compare_metric(value: Decimal, operator: str, threshold: Decimal) -> bool:
    """按配置运算符严格比对指标值与阈值。"""
    op = str(operator or "").strip()
    if op == ">":
        return value > threshold
    if op == "<":
        return value < threshold
    if op == ">=":
        return value >= threshold
    if op == "<=":
        return value <= threshold
    if op in ("=", "=="):
        return value == threshold
    logger.warning("未知的规则比较运算符: %s", operator)
    return False


def refresh_rules_cache() -> List[Dict[str, Any]]:
    """重新查询所有启用的告警规则并回填至共享缓存 `alert_rules:enabled`。"""
    rules = AlertRule.query.filter_by(is_enabled=True).order_by(AlertRule.id.asc()).all()
    rules_data = [rule.to_dict() for rule in rules]
    cache.set(ENABLED_RULES_CACHE_KEY, rules_data, ttl=ENABLED_RULES_CACHE_TTL)
    return rules_data


def get_enabled_rules() -> List[Dict[str, Any]]:
    """优先从缓存读取启用的告警规则列表；缓存未命中时查库并回填（TTL=3600s）。"""
    cached = cache.get(ENABLED_RULES_CACHE_KEY)
    if isinstance(cached, list):
        return cached
    return refresh_rules_cache()


def _evaluate_category_value(
    category: str,
    raw_value: Any,
    operator: str,
    threshold: Decimal,
) -> Tuple[bool, Optional[str], bool]:
    """比对单个维度的指标值是否超标。

    返回 `(is_breached, metric_value_str, is_valid)`：
    - `is_valid=False` 表示输入缺少有效可比对数值，应跳过本条规则。
    """
    # stock 维度支持单数值或 list[dict]（逐项比对 quantity），同时兼容单 dict
    if category == "stock" and isinstance(raw_value, (list, dict)):
        items = [raw_value] if isinstance(raw_value, dict) else raw_value
        valid_entries: List[Tuple[Decimal, Any, Optional[str]]] = []
        breached_entries: List[Tuple[Decimal, Any, Optional[str]]] = []

        for item in items:
            if not isinstance(item, dict):
                continue
            raw_qty = item.get("quantity")
            qty_dec = _to_decimal(raw_qty)
            if qty_dec is None:
                continue
            grain_type = item.get("grain_type")
            grain_label = str(grain_type).strip() if grain_type is not None and str(grain_type).strip() else None
            valid_entries.append((qty_dec, raw_qty, grain_label))
            if _compare_metric(qty_dec, operator, threshold):
                breached_entries.append((qty_dec, raw_qty, grain_label))

        if not valid_entries:
            return False, None, False
        if not breached_entries:
            return False, None, True

        # 选取最具代表性的超标项用于记录指标快照
        op = str(operator or "").strip()
        if op in ("<", "<="):
            chosen = min(breached_entries, key=lambda x: x[0])
        elif op in (">", ">="):
            chosen = max(breached_entries, key=lambda x: x[0])
        else:
            chosen = breached_entries[0]

        _, raw_qty, grain_label = chosen
        metric_text = f"{grain_label}:{raw_qty}" if grain_label else str(raw_qty)
        return True, metric_text, True

    metric_dec = _to_decimal(raw_value)
    if metric_dec is None:
        return False, None, False

    if _compare_metric(metric_dec, operator, threshold):
        return True, str(raw_value), True
    return False, None, True


def _update_warehouse_status(warehouse_id: int, risk_level: str) -> None:
    """根据新生成的告警等级联动更新粮库运行状态。

    规则：
    - 高风险：置为 `'DANGER'`；
    - 中/低风险：若原状态为 `'NORMAL'` 则升级为 `'WARNING'`。
    """
    warehouse = db.session.get(Warehouse, warehouse_id)
    if warehouse is None:
        return
    if risk_level == "高":
        warehouse.status = "DANGER"
    elif risk_level in ("中", "低") and warehouse.status == "NORMAL":
        warehouse.status = "WARNING"


CAPACITY_RATE_EXPLICIT_KEYWORDS = ("使用率", "库容", "占比", "百分比", "%")
CAPACITY_OVERAGE_KEYWORDS = ("超额", "爆仓", "满仓", "超容")


def _is_capacity_rate_rule(rule: Dict[str, Any]) -> bool:
    """判断一条 stock 规则是否按库容使用率(%)比对。

    - 名称含「使用率/库容/占比/百分比/%」：任意比较运算符（含 <、<=、>、>=）均按库容使用率(%)比对；
    - 名称含「超额/爆仓/满仓/超容」且运算符为 > / >=：按库容使用率(%)比对；
    - 其余 stock 规则：按库存吨数比对。
    """
    if rule.get("category") != "stock":
        return False
    name = str(rule.get("rule_name") or "")
    if any(kw in name for kw in CAPACITY_RATE_EXPLICIT_KEYWORDS):
        return True
    op = str(rule.get("operator") or "").strip()
    if op in (">", ">=") and any(kw in name for kw in CAPACITY_OVERAGE_KEYWORDS):
        return True
    return False


def _compute_warehouse_capacity_snapshot(warehouse_id: int) -> Optional[Tuple[Decimal, Decimal, Decimal]]:
    """计算粮库当前总库存、总库容及库容使用率(%)，返回 (total_qty, capacity, rate_pct)。"""
    from models.monitor import GrainStock

    warehouse = db.session.get(Warehouse, warehouse_id)
    if warehouse is None or warehouse.capacity is None:
        return None
    capacity = _to_decimal(warehouse.capacity)
    if capacity is None or capacity <= Decimal("0"):
        return None

    stocks = GrainStock.query.filter_by(warehouse_id=warehouse_id).all()
    total_qty = sum((_to_decimal(s.quantity) or Decimal("0")) for s in stocks)
    rate_pct = (total_qty / capacity) * Decimal("100")
    return total_qty, capacity, rate_pct


def evaluate_warehouse_metrics(
    warehouse_id: int,
    metrics: Dict[str, Any],
    target_rule_id: Optional[int] = None,
    immediate: bool = False,
) -> List[Dict[str, Any]]:
    """对指定粮库的实时指标执行预警规则评估、防抖计数与抑制去重。

    参数:
        warehouse_id: 粮库 ID
        metrics: 指标字典，键可包含 temp / humidity / stock / weather / road / capacity_rate
        target_rule_id: 可选，若指定则仅评估该条规则（用于新建/修改规则后的定向即时巡检）
        immediate: 可选，若为 True 则跳过连续防抖累计直接判定（用于规则保存巡检与人工离散库存变更）

    返回:
        本次评估新生成的风险告警 dict 列表
    """
    if not isinstance(metrics, dict) or not metrics:
        return []

    try:
        wh_id = int(warehouse_id)
    except (ValueError, TypeError):
        logger.warning("预警评估忽略非法 warehouse_id: %r", warehouse_id)
        return []

    rules = get_enabled_rules()
    if not rules:
        return []

    triggered_alerts: List[Dict[str, Any]] = []
    capacity_snapshot_loaded = False
    capacity_snapshot: Optional[Tuple[Decimal, Decimal, Decimal]] = None

    for rule in rules:
        if not isinstance(rule, dict):
            continue
        if not rule.get("is_enabled", True):
            continue

        try:
            rule_id = int(rule["id"])
        except (KeyError, ValueError, TypeError):
            continue

        if target_rule_id is not None and rule_id != int(target_rule_id):
            continue

        rule_wh_id = rule.get("warehouse_id")
        if rule_wh_id is not None:
            try:
                if int(rule_wh_id) != wh_id:
                    continue
            except (ValueError, TypeError):
                continue

        category = rule.get("category")
        if category not in SUPPORTED_CATEGORIES:
            continue

        is_cap_rule = _is_capacity_rate_rule(rule)
        if category not in metrics and not (is_cap_rule and "capacity_rate" in metrics):
            continue

        threshold_dec = _to_decimal(rule.get("threshold"))
        if threshold_dec is None:
            logger.warning("预警规则阈值无效，已跳过: rule=%r", rule)
            continue

        operator = str(rule.get("operator", "")).strip()
        raw_metric = metrics.get(category)

        if is_cap_rule:
            if not capacity_snapshot_loaded:
                capacity_snapshot = _compute_warehouse_capacity_snapshot(wh_id)
                capacity_snapshot_loaded = True
            if capacity_snapshot is not None:
                total_qty, cap_qty, rate_pct = capacity_snapshot
                is_breached = _compare_metric(rate_pct, operator, threshold_dec)
                is_valid = True
                rate_str = f"{rate_pct:.1f}%"
                metric_value_str = f"库容使用率 {rate_str} ({total_qty:.2f}/{cap_qty:.2f}吨)"
            elif "capacity_rate" in metrics:
                rate_dec = _to_decimal(metrics.get("capacity_rate"))
                if rate_dec is None:
                    continue
                is_breached = _compare_metric(rate_dec, operator, threshold_dec)
                is_valid = True
                metric_value_str = f"库容使用率 {rate_dec:.1f}%"
            else:
                continue
        else:
            if raw_metric is None:
                continue
            is_breached, metric_value_str, is_valid = _evaluate_category_value(
                category=category,
                raw_value=raw_metric,
                operator=operator,
                threshold=threshold_dec,
            )

        if not is_valid:
            continue

        debounce_key = f"debounce:{wh_id}:{rule_id}"
        suppress_key = f"suppress:{wh_id}:{rule_id}"

        # 1. 未超标：清零防抖计数，继续下一条规则
        if not is_breached:
            cache.delete(debounce_key)
            continue

        # 2. 超标：累加连续超标次数（防抖）
        # 对库容使用率风险及规则即时巡检/人工离散变更，命中即直接触发，避免因防抖次数漏报
        try:
            trigger_count = max(1, int(rule.get("trigger_count") or 1))
        except (ValueError, TypeError):
            trigger_count = 1

        if immediate or is_cap_rule:
            current_count = trigger_count
        else:
            current_count = cache.incr(debounce_key, 1, ttl=DEBOUNCE_CACHE_TTL)

        if current_count < trigger_count:
            logger.debug(
                "防抖累计中: warehouse_id=%s rule_id=%s count=%s/%s value=%s",
                wh_id,
                rule_id,
                current_count,
                trigger_count,
                metric_value_str,
            )
            continue

        # 3. 抑制期检查：10 分钟内相同粮库+规则不重复生成告警
        if cache.exists(suppress_key):
            logger.debug(
                "告警处于静默抑制期，跳过重复生成: warehouse_id=%s rule_id=%s",
                wh_id,
                rule_id,
            )
            continue

        # 4. 生成告警工单并联动更新粮库状态
        risk_level = str(rule.get("risk_level") or "中")
        alert_type = str(rule.get("rule_name") or f"{category}预警")[:50]
        metric_snapshot = str(metric_value_str if metric_value_str is not None else raw_metric)[:100]

        alert = RiskAlert(
            warehouse_id=wh_id,
            rule_id=rule_id,
            alert_type=alert_type,
            risk_level=risk_level,
            metric_value=metric_snapshot,
            status="PENDING",
            created_at=datetime.now(),
        )

        try:
            db.session.add(alert)
            _update_warehouse_status(wh_id, risk_level)
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logger.exception(
                "生成风险告警工单失败 (warehouse_id=%s, rule_id=%s): %s",
                wh_id,
                rule_id,
                exc,
            )
            continue

        # 5. 写入 600 秒抑制标记并清零防抖计数
        cache.set(suppress_key, "1", ttl=SUPPRESS_CACHE_TTL)
        cache.delete(debounce_key)

        triggered_alerts.append(alert.to_dict())
        logger.info(
            "触发风险告警: alert_id=%s warehouse_id=%s rule_id=%s level=%s value=%s",
            alert.id,
            wh_id,
            rule_id,
            risk_level,
            metric_snapshot,
        )

    return triggered_alerts


def evaluate_all_warehouses_capacity() -> List[Dict[str, Any]]:
    """对全部启用粮库即时评估库存/库容超额风险规则（兼容旧调用入口）。"""
    active_warehouses = Warehouse.query.filter(Warehouse.is_active.is_(True)).all()
    all_triggered: List[Dict[str, Any]] = []
    for wh in active_warehouses:
        snap = _compute_warehouse_capacity_snapshot(wh.id)
        if snap is None:
            continue
        _, _, rate_pct = snap
        all_triggered.extend(
            evaluate_warehouse_metrics(wh.id, {"capacity_rate": float(rate_pct)})
        )
    return all_triggered


WEATHER_LEVEL_SCORE = {"黄": 1, "橙": 2, "红": 3}


def evaluate_rule_across_warehouses(rule_id: int) -> List[Dict[str, Any]]:
    """新建、修改或重新启用预警规则后，对适用启用粮库的当前实时数据立即巡检该规则。

    覆盖全部 5 个监测维度（temp / humidity / stock / weather / road），
    仅针对 target_rule_id 评估，避免重复触发其他旧规则。
    """
    from models.monitor import GrainStock, RoadStatus, WarehouseRoad, WeatherAlert

    rule = db.session.get(AlertRule, rule_id)
    if rule is None or not rule.is_enabled:
        return []

    wh_query = Warehouse.query.filter(Warehouse.is_active.is_(True))
    if rule.warehouse_id is not None:
        wh_query = wh_query.filter(Warehouse.id == rule.warehouse_id)
    warehouses = wh_query.order_by(Warehouse.id.asc()).all()
    if not warehouses:
        return []

    category = rule.category
    all_weather = WeatherAlert.query.order_by(WeatherAlert.created_at.desc()).all() if category == "weather" else []

    all_triggered: List[Dict[str, Any]] = []
    for wh in warehouses:
        metrics: Dict[str, Any] = {}
        if category == "temp":
            if wh.current_temp is not None:
                metrics["temp"] = float(wh.current_temp)
        elif category == "humidity":
            if wh.current_humidity is not None:
                metrics["humidity"] = float(wh.current_humidity)
        elif category == "stock":
            stocks = GrainStock.query.filter_by(warehouse_id=wh.id).all()
            if stocks:
                metrics["stock"] = [
                    {"grain_type": s.grain_type, "quantity": float(s.quantity or 0)}
                    for s in stocks
                ]
            snap = _compute_warehouse_capacity_snapshot(wh.id)
            if snap is not None:
                _, _, rate_pct = snap
                metrics["capacity_rate"] = float(rate_pct)
        elif category == "weather":
            addr = f"{wh.address or ''} {wh.name or ''}"
            scores = []
            for wa in all_weather:
                region = str(wa.region or "").strip()
                if region and (region in addr or any(seg in addr for seg in (region[:2], region[:3]) if len(seg) >= 2)):
                    sc = WEATHER_LEVEL_SCORE.get(str(wa.level or "").strip(), 0)
                    if sc > 0:
                        scores.append(sc)
            if scores:
                metrics["weather"] = max(scores)
        elif category == "road":
            roads = (
                RoadStatus.query.join(WarehouseRoad, WarehouseRoad.road_id == RoadStatus.id)
                .filter(WarehouseRoad.warehouse_id == wh.id)
                .all()
            )
            if roads:
                metrics["road"] = max(int(r.severity or 0) for r in roads)

        if not metrics:
            continue

        all_triggered.extend(
            evaluate_warehouse_metrics(
                wh.id,
                metrics,
                target_rule_id=rule.id,
                immediate=True,
            )
        )

    return all_triggered


def _scan_pending_alerts_timeout_impl(timeout_minutes: int = 10) -> int:
    """扫描超时未确认告警并更新 last_remind_at 的核心实现。"""
    now = datetime.now()
    cutoff = now - timedelta(minutes=int(timeout_minutes))

    try:
        overdue_alerts = (
            RiskAlert.query.filter(
                RiskAlert.status == "PENDING",
                RiskAlert.created_at <= cutoff,
                or_(
                    RiskAlert.last_remind_at.is_(None),
                    RiskAlert.last_remind_at <= cutoff,
                ),
            )
            .order_by(RiskAlert.created_at.asc())
            .all()
        )
        if not overdue_alerts:
            return 0

        for alert in overdue_alerts:
            alert.last_remind_at = now
            logger.warning(
                "风险告警超时未确认提醒: alert_id=%s warehouse_id=%s type=%s level=%s created_at=%s",
                alert.id,
                alert.warehouse_id,
                alert.alert_type,
                alert.risk_level,
                alert.created_at,
            )

        db.session.commit()
        return len(overdue_alerts)
    except Exception as exc:
        db.session.rollback()
        logger.exception("超时未确认告警定时扫描异常: %s", exc)
        return 0


def scan_pending_alerts_timeout(app=None, timeout_minutes: int = 10) -> int:
    """定时扫描超过指定分钟未确认的 PENDING 告警并更新提醒时间。

    兼容 APScheduler 后台线程调用（传入 `app` 自动推入应用上下文）
    以及在已有 Flask 应用上下文中直接调用。
    """
    if app is not None:
        with app.app_context():
            return _scan_pending_alerts_timeout_impl(timeout_minutes=timeout_minutes)
    return _scan_pending_alerts_timeout_impl(timeout_minutes=timeout_minutes)
