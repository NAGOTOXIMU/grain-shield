import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests

from extensions import db
from models.monitor import RoadStatus, Warehouse, WarehouseRoad, WeatherAlert
from models.system import ApiConfig
from services.cleaner_service import trigger_alert_engine

logger = logging.getLogger(__name__)

# 气象预警等级规范化及数值映射（红=3 / 橙=2 / 黄=1）
WEATHER_LEVEL_NORMALIZE = {
    "红": "红",
    "红色": "红",
    "red": "红",
    "3": "红",
    "橙": "橙",
    "橙色": "橙",
    "orange": "橙",
    "2": "橙",
    "黄": "黄",
    "黄色": "黄",
    "yellow": "黄",
    "1": "黄",
}
WEATHER_LEVEL_SCORE = {"红": 3, "橙": 2, "黄": 1}

# 道路通行状态规范化及数值映射（封闭=3 / 拥堵=2 / 畅通=0）
ROAD_STATUS_NORMALIZE = {
    "封闭": "封闭",
    "阻断": "封闭",
    "中断": "封闭",
    "closed": "封闭",
    "拥堵": "拥堵",
    "缓行": "拥堵",
    "congested": "拥堵",
    "畅通": "畅通",
    "正常": "畅通",
    "smooth": "畅通",
    "open": "畅通",
}
ROAD_STATUS_SCORE = {"封闭": 3, "拥堵": 2, "畅通": 0}


def _parse_datetime(raw: Any) -> datetime:
    """兼容解析常见时间字符串，失败则返回当前时间。"""
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, str) and raw.strip():
        text = raw.strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(text[:19], fmt)
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            pass
    return datetime.now()


def _extract_records(payload: Any, list_keys: Tuple[str, ...]) -> List[Dict[str, Any]]:
    """从外部接口 JSON 响应中提取列表记录，兼容多种常见包裹结构。"""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in list_keys:
            val = payload.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]
            if isinstance(val, dict):
                return [val]
        # 若顶层本身就是单条业务对象
        if any(k in payload for k in ("disaster_type", "level", "road_name", "status")):
            return [payload]
        return []
    raise ValueError(f"无法解析外部接口响应结构: {type(payload).__name__}")


def _match_warehouses_by_region(
    region: str, warehouses: List[Warehouse], explicit_warehouse_id: Optional[int] = None
) -> List[Warehouse]:
    """根据影响区域文本或显式粮库ID匹配受影响粮库列表。"""
    if explicit_warehouse_id is not None:
        return [w for w in warehouses if w.id == explicit_warehouse_id]

    cleaned_region = (region or "").strip()
    if not cleaned_region:
        return []
    if cleaned_region in ("全域", "全国", "all", "ALL"):
        return list(warehouses)

    matched: List[Warehouse] = []
    # 提取省/市/县/区拆分后的地名关键字（长度>=2）
    tokens = [
        tok.strip()
        for tok in re.split(r"[省市县区自治区特别行政区,\s、]+", cleaned_region)
        if len(tok.strip()) >= 2
    ]

    for wh in warehouses:
        haystack = f"{wh.name or ''} {wh.address or ''}"
        if cleaned_region in haystack or (wh.address and wh.address in cleaned_region):
            matched.append(wh)
            continue
        if any(tok in haystack for tok in tokens):
            matched.append(wh)

    return matched


def _mark_disconnected(config: ApiConfig) -> None:
    """将数据源连接状态更新为 DISCONNECTED 并安全提交。"""
    try:
        db.session.rollback()
        cfg = db.session.get(ApiConfig, config.id)
        if cfg is not None:
            cfg.connection_status = "DISCONNECTED"
            db.session.commit()
    except Exception as db_exc:
        db.session.rollback()
        logger.exception("更新数据源[%s]断连状态失败: %s", config.api_name, db_exc)


def _pull_weather_source(config: ApiConfig) -> Dict[str, Any]:
    """拉取气象灾害预警数据，写入 t_weather_alert 并触发预警引擎。"""
    headers: Dict[str, str] = {}
    if config.api_key:
        headers["X-API-Key"] = config.api_key

    try:
        resp = requests.get(config.base_url, headers=headers, timeout=3)
        if resp.status_code != 200:
            raise ValueError(f"气象接口返回非200状态码: HTTP {resp.status_code}")

        payload = resp.json()
        items = _extract_records(payload, ("data", "alerts", "items", "list", "records"))

        now = datetime.now()
        warehouses = Warehouse.query.all()
        pending_triggers: List[Tuple[int, int]] = []
        inserted_count = 0

        for item in items:
            raw_level = str(item.get("level", "")).strip()
            norm_level = WEATHER_LEVEL_NORMALIZE.get(raw_level.lower()) or WEATHER_LEVEL_NORMALIZE.get(raw_level)
            if norm_level not in WEATHER_LEVEL_SCORE:
                raise ValueError(f"气象预警等级字段非法: {raw_level!r}")

            disaster_type = str(item.get("disaster_type") or item.get("type") or "气象灾害").strip()[:50]
            region = str(item.get("region") or item.get("area") or "全域").strip()[:100]
            content = str(
                item.get("content")
                or item.get("description")
                or f"{region}发布{disaster_type}{norm_level}色预警，请注意粮库防灾减损。"
            ).strip()
            effective_time = _parse_datetime(item.get("effective_time"))

            alert_row = WeatherAlert(
                disaster_type=disaster_type,
                level=norm_level,
                region=region,
                content=content,
                effective_time=effective_time,
                created_at=now,
            )
            db.session.add(alert_row)
            inserted_count += 1

            explicit_wh_id = item.get("warehouse_id")
            if explicit_wh_id is not None:
                try:
                    explicit_wh_id = int(explicit_wh_id)
                except (ValueError, TypeError):
                    explicit_wh_id = None

            score = WEATHER_LEVEL_SCORE[norm_level]
            for wh in _match_warehouses_by_region(region, warehouses, explicit_wh_id):
                pending_triggers.append((wh.id, score))

        config.connection_status = "NORMAL"
        config.last_sync_at = now
        db.session.commit()

        triggered_alerts: List[Dict[str, Any]] = []
        for wh_id, score in pending_triggers:
            triggered_alerts.extend(trigger_alert_engine(wh_id, {"weather": score}))

        return {
            "status": "NORMAL",
            "records": inserted_count,
            "triggered_alerts": triggered_alerts,
            "error": None,
        }
    except Exception as exc:
        logger.error("外部气象数据源拉取异常 (url=%s): %s", config.base_url, exc)
        _mark_disconnected(config)
        return {
            "status": "DISCONNECTED",
            "records": 0,
            "triggered_alerts": [],
            "error": str(exc),
        }


def _pull_traffic_source(config: ApiConfig) -> Dict[str, Any]:
    """拉取交通路况数据，更新/写入 t_road_status 并触发关联粮库预警引擎。"""
    headers: Dict[str, str] = {}
    if config.api_key:
        headers["X-API-Key"] = config.api_key

    try:
        resp = requests.get(config.base_url, headers=headers, timeout=3)
        if resp.status_code != 200:
            raise ValueError(f"交通接口返回非200状态码: HTTP {resp.status_code}")

        payload = resp.json()
        items = _extract_records(payload, ("data", "roads", "items", "list", "records"))

        now = datetime.now()
        pending_triggers: List[Tuple[int, int]] = []
        updated_count = 0

        for item in items:
            road_name = str(item.get("road_name") or item.get("name") or "").strip()[:100]
            if not road_name:
                raise ValueError("交通路况记录缺少有效的 road_name 字段")

            raw_status = str(item.get("status", "")).strip()
            norm_status = ROAD_STATUS_NORMALIZE.get(raw_status.lower()) or ROAD_STATUS_NORMALIZE.get(raw_status)
            if norm_status not in ROAD_STATUS_SCORE:
                raise ValueError(f"道路通行状态字段非法: {raw_status!r}")

            default_score = ROAD_STATUS_SCORE[norm_status]
            raw_severity = item.get("severity")
            if raw_severity is not None:
                try:
                    severity = int(raw_severity)
                except (ValueError, TypeError) as exc:
                    raise ValueError(f"道路严重等级字段非法: {raw_severity!r}") from exc
                severity = max(0, min(3, severity))
            else:
                severity = default_score

            road = RoadStatus.query.filter_by(road_name=road_name).first()
            if road is not None:
                road.status = norm_status
                road.severity = severity
                road.updated_at = now
            else:
                road = RoadStatus(
                    road_name=road_name,
                    status=norm_status,
                    severity=severity,
                    updated_at=now,
                )
                db.session.add(road)
                db.session.flush()
            updated_count += 1

            # 收集关联粮库ID
            linked_wh_ids = {
                link.warehouse_id
                for link in WarehouseRoad.query.filter_by(road_id=road.id).all()
            }
            if item.get("warehouse_id") is not None:
                try:
                    linked_wh_ids.add(int(item["warehouse_id"]))
                except (ValueError, TypeError):
                    pass

            road_metric = ROAD_STATUS_SCORE[norm_status]
            for wh_id in linked_wh_ids:
                pending_triggers.append((wh_id, road_metric))

        config.connection_status = "NORMAL"
        config.last_sync_at = now
        db.session.commit()

        triggered_alerts: List[Dict[str, Any]] = []
        for wh_id, road_metric in pending_triggers:
            triggered_alerts.extend(trigger_alert_engine(wh_id, {"road": road_metric}))

        return {
            "status": "NORMAL",
            "records": updated_count,
            "triggered_alerts": triggered_alerts,
            "error": None,
        }
    except Exception as exc:
        logger.error("外部交通数据源拉取异常 (url=%s): %s", config.base_url, exc)
        _mark_disconnected(config)
        return {
            "status": "DISCONNECTED",
            "records": 0,
            "triggered_alerts": [],
            "error": str(exc),
        }


def _pull_weather_and_traffic_impl() -> Dict[str, Any]:
    """在有效 Flask app_context 内执行气象与交通外部数据拉取。"""
    summary: Dict[str, Any] = {
        "synced_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "weather": {"status": "MISSING", "records": 0, "triggered_alerts": [], "error": None},
        "traffic": {"status": "MISSING", "records": 0, "triggered_alerts": [], "error": None},
    }

    try:
        weather_cfg = ApiConfig.query.filter_by(api_name="气象").first()
        if weather_cfg is not None:
            summary["weather"] = _pull_weather_source(weather_cfg)
        else:
            logger.warning("未在 t_api_config 中找到 api_name='气象' 的配置，跳过气象拉取")
    except Exception as exc:
        logger.exception("执行气象外部数据源拉取任务失败: %s", exc)
        summary["weather"] = {
            "status": "DISCONNECTED",
            "records": 0,
            "triggered_alerts": [],
            "error": str(exc),
        }

    try:
        traffic_cfg = ApiConfig.query.filter_by(api_name="交通").first()
        if traffic_cfg is not None:
            summary["traffic"] = _pull_traffic_source(traffic_cfg)
        else:
            logger.warning("未在 t_api_config 中找到 api_name='交通' 的配置，跳过交通拉取")
    except Exception as exc:
        logger.exception("执行交通外部数据源拉取任务失败: %s", exc)
        summary["traffic"] = {
            "status": "DISCONNECTED",
            "records": 0,
            "triggered_alerts": [],
            "error": str(exc),
        }

    return summary


def pull_weather_and_traffic(app=None) -> Dict[str, Any]:
    """
    定时拉取气象与交通外部数据源的统一入口：
    - 兼容在 app.app_context() 内外调用；若传入 app 则自动进入应用上下文。
    - 单源失败、超时或解析异常时自动将对应 t_api_config.connection_status 置为 DISCONNECTED，绝不宕机。
    """
    if app is not None:
        with app.app_context():
            return _pull_weather_and_traffic_impl()
    return _pull_weather_and_traffic_impl()
