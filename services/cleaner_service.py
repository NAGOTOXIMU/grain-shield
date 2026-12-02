import logging
import math
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple, Union

from extensions import db
from models.business import Vehicle
from models.monitor import GrainStock, Warehouse
from utils import cache

logger = logging.getLogger(__name__)

# 物理阈值边界常量
TEMP_MIN = -40.0
TEMP_MAX = 80.0
HUMIDITY_MIN = 0.0
HUMIDITY_MAX = 100.0
LNG_MIN = -180.0
LNG_MAX = 180.0
LAT_MIN = -90.0
LAT_MAX = 90.0
STOCK_MAX = 9999999999.99  # DECIMAL(12, 2) 上限

# 允许的车辆行驶状态集合
ALLOWED_DRIVING_STATUSES = {"空闲", "行驶中", "停靠", "异常", "运输中", "离线"}


def _parse_positive_int(value: Any, field_name: str) -> Tuple[bool, Union[int, str]]:
    """严格校验正整数，拒绝 None、空串、布尔值、小数与非数字乱码。"""
    if value is None:
        return False, f"字段 {field_name} 不能为空"
    if isinstance(value, bool):
        return False, f"字段 {field_name} 类型错误，不能为布尔值"
    if isinstance(value, int):
        if value <= 0:
            return False, f"字段 {field_name} 必须为正整数: {value}"
        return True, value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return False, f"字段 {field_name} 不能为空字符串"
        if text.isdigit():
            parsed = int(text)
            if parsed <= 0:
                return False, f"字段 {field_name} 必须为正整数: {value}"
            return True, parsed
        return False, f"字段 {field_name} 包含非整数乱码: {value!r}"
    return False, f"字段 {field_name} 必须为正整数，当前值非法: {value!r}"


def _parse_finite_float(value: Any, field_name: str) -> Tuple[bool, Union[float, str]]:
    """严格校验有限浮点数，拦截空值、空串、布尔值、非数字乱码及 NaN/Inf。"""
    if value is None:
        return False, f"字段 {field_name} 不能为空"
    if isinstance(value, bool):
        return False, f"字段 {field_name} 类型错误，不能为布尔值"
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return False, f"字段 {field_name} 不能为空字符串"
        try:
            num = float(text)
        except (ValueError, TypeError, OverflowError):
            return False, f"字段 {field_name} 非合法数值: {value!r}"
    elif isinstance(value, (int, float, Decimal)):
        try:
            num = float(value)
        except (ValueError, TypeError, OverflowError):
            return False, f"字段 {field_name} 非合法数值: {value!r}"
    else:
        return False, f"字段 {field_name} 类型错误，必须为数值: {value!r}"

    if not math.isfinite(num):
        return False, f"字段 {field_name} 不能为 NaN 或无穷大: {value!r}"

    return True, num


def trigger_alert_engine(warehouse_id: int, metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    延迟导入并调用预警引擎 evaluate_warehouse_metrics。
    若预警引擎尚未就绪或调用异常，捕获并记录日志，确保采集主链路不崩溃。
    """
    try:
        from services.alert_engine import evaluate_warehouse_metrics
    except ImportError:
        logger.warning("预警引擎 services.alert_engine 暂未就绪，跳过规则评估")
        return []

    try:
        triggered = evaluate_warehouse_metrics(warehouse_id, metrics)
        return triggered if isinstance(triggered, list) else []
    except Exception as exc:
        logger.exception(
            "调用预警引擎评估异常 (warehouse_id=%s, metrics=%s): %s",
            warehouse_id,
            metrics,
            exc,
        )
        return []


def clean_iot_payload(payload: Any) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """
    清洗与校验 IoT 传感器上报数据包：
    - 必填：warehouse_id（正整数）、temp（-40~80℃）、humidity（0~100%）
    - 可选：grain_type + quantity / stock（>=0），safe_threshold（>=0）
    - 拦截空值/None/空串、非数字乱码（如 "abc"、"NaN"、inf）、物理超限值
    - 非法数据记录错误日志并返回 (False, 中文错误原因)，绝不抛异常崩溃
    """
    try:
        if not isinstance(payload, dict):
            err = "IoT 上报数据格式错误，必须为 JSON 对象"
            logger.error("IoT脏数据拦截: %s | raw=%r", err, payload)
            return False, err

        # 1. 校验 warehouse_id
        ok_wh, wh_val = _parse_positive_int(payload.get("warehouse_id"), "warehouse_id")
        if not ok_wh:
            logger.error("IoT脏数据拦截: %s | payload=%r", wh_val, payload)
            return False, str(wh_val)

        # 2. 校验温度 temp (-40 ~ 80℃)
        raw_temp = payload["temp"] if "temp" in payload else payload.get("temperature")
        ok_temp, temp_val = _parse_finite_float(raw_temp, "temp")
        if not ok_temp:
            logger.error("IoT脏数据拦截: %s | payload=%r", temp_val, payload)
            return False, str(temp_val)
        assert isinstance(temp_val, float)
        if temp_val < TEMP_MIN or temp_val > TEMP_MAX:
            err = f"温度值超出物理合理范围({TEMP_MIN:g}~{TEMP_MAX:g}℃): {temp_val}"
            logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
            return False, err

        # 3. 校验湿度 humidity (0 ~ 100%)
        raw_hum = payload.get("humidity")
        ok_hum, hum_val = _parse_finite_float(raw_hum, "humidity")
        if not ok_hum:
            logger.error("IoT脏数据拦截: %s | payload=%r", hum_val, payload)
            return False, str(hum_val)
        assert isinstance(hum_val, float)
        if hum_val < HUMIDITY_MIN or hum_val > HUMIDITY_MAX:
            err = f"湿度值超出物理合理范围({HUMIDITY_MIN:g}~{HUMIDITY_MAX:g}%): {hum_val}"
            logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
            return False, err

        cleaned: Dict[str, Any] = {
            "warehouse_id": int(wh_val),
            "temp": round(temp_val, 2),
            "humidity": round(hum_val, 2),
        }

        # 4. 可选库存字段校验：grain_type + quantity / stock
        has_grain_type = "grain_type" in payload
        has_quantity = "quantity" in payload
        has_stock = "stock" in payload

        if has_grain_type or has_quantity or has_stock:
            grain_type: Optional[str] = None
            if has_grain_type:
                raw_gt = payload.get("grain_type")
                if not isinstance(raw_gt, str) or not raw_gt.strip():
                    err = "字段 grain_type 不能为空且必须为非空文本"
                    logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
                    return False, err
                grain_type = raw_gt.strip()
                if len(grain_type) > 50:
                    err = "字段 grain_type 长度不能超过 50 个字符"
                    logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
                    return False, err

            if has_quantity or has_stock:
                stock_field = "quantity" if has_quantity else "stock"
                raw_stock = payload.get(stock_field)
                ok_stock, stock_val = _parse_finite_float(raw_stock, stock_field)
                if not ok_stock:
                    logger.error("IoT脏数据拦截: %s | payload=%r", stock_val, payload)
                    return False, str(stock_val)
                assert isinstance(stock_val, float)
                if stock_val < 0:
                    err = f"库存数量不能为负数: {stock_val}"
                    logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
                    return False, err
                if stock_val > STOCK_MAX:
                    err = f"库存数量超出系统上限: {stock_val}"
                    logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
                    return False, err
                cleaned["stock"] = round(stock_val, 2)
                if grain_type is not None:
                    cleaned["grain_type"] = grain_type
            elif grain_type is not None:
                err = "提供 grain_type 时必须同时提供有效的库存数量(quantity 或 stock)"
                logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
                return False, err

        # 可选安全库存警戒线校验
        if "safe_threshold" in payload and payload.get("safe_threshold") is not None:
            ok_st, st_val = _parse_finite_float(
                payload.get("safe_threshold"), "safe_threshold"
            )
            if not ok_st:
                logger.error("IoT脏数据拦截: %s | payload=%r", st_val, payload)
                return False, str(st_val)
            assert isinstance(st_val, float)
            if st_val < 0 or st_val > STOCK_MAX:
                err = f"安全库存警戒线超出合法范围(>=0): {st_val}"
                logger.error("IoT脏数据拦截: %s | payload=%r", err, payload)
                return False, err
            cleaned["safe_threshold"] = round(st_val, 2)

        return True, cleaned
    except Exception as exc:
        err = f"IoT 数据清洗过程发生异常: {exc}"
        logger.exception("IoT脏数据拦截(未预期异常): %s | payload=%r", err, payload)
        return False, "IoT 数据格式异常，请检查上报内容"


def clean_gps_payload(payload: Any) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """
    清洗与校验车辆 GPS 上报数据包：
    - 必填：plate_number（或 vehicle_id）、lng（-180~180）、lat（-90~90）
    - 行驶状态：driving_status（若传入则不可为空/乱码，需为合法状态；未传默认 '行驶中'）
    - 拦截空值、乱码与越界坐标
    """
    try:
        if not isinstance(payload, dict):
            err = "GPS 上报数据格式错误，必须为 JSON 对象"
            logger.error("GPS脏数据拦截: %s | raw=%r", err, payload)
            return False, err

        has_plate = "plate_number" in payload and payload.get("plate_number") is not None
        has_vid = "vehicle_id" in payload and payload.get("vehicle_id") is not None

        if not has_plate and not has_vid:
            err = "缺少必填字段：车牌号(plate_number)或车辆ID(vehicle_id)"
            logger.error("GPS脏数据拦截: %s | payload=%r", err, payload)
            return False, err

        cleaned: Dict[str, Any] = {}

        if has_plate:
            raw_plate = payload.get("plate_number")
            if not isinstance(raw_plate, str) or not raw_plate.strip():
                err = "车牌号(plate_number)不能为空且必须为文本"
                logger.error("GPS脏数据拦截: %s | payload=%r", err, payload)
                return False, err
            plate_number = raw_plate.strip()
            if len(plate_number) < 2 or len(plate_number) > 20:
                err = f"车牌号(plate_number)长度非法(需2-20字符): {plate_number!r}"
                logger.error("GPS脏数据拦截: %s | payload=%r", err, payload)
                return False, err
            cleaned["plate_number"] = plate_number

        if has_vid:
            ok_vid, vid_val = _parse_positive_int(payload.get("vehicle_id"), "vehicle_id")
            if not ok_vid:
                logger.error("GPS脏数据拦截: %s | payload=%r", vid_val, payload)
                return False, str(vid_val)
            cleaned["vehicle_id"] = int(vid_val)

        # 校验经度 lng (-180 ~ 180)
        ok_lng, lng_val = _parse_finite_float(payload.get("lng"), "lng")
        if not ok_lng:
            logger.error("GPS脏数据拦截: %s | payload=%r", lng_val, payload)
            return False, str(lng_val)
        assert isinstance(lng_val, float)
        if lng_val < LNG_MIN or lng_val > LNG_MAX:
            err = f"经度(lng)超出合法范围({LNG_MIN:g}~{LNG_MAX:g}): {lng_val}"
            logger.error("GPS脏数据拦截: %s | payload=%r", err, payload)
            return False, err

        # 校验纬度 lat (-90 ~ 90)
        ok_lat, lat_val = _parse_finite_float(payload.get("lat"), "lat")
        if not ok_lat:
            logger.error("GPS脏数据拦截: %s | payload=%r", lat_val, payload)
            return False, str(lat_val)
        assert isinstance(lat_val, float)
        if lat_val < LAT_MIN or lat_val > LAT_MAX:
            err = f"纬度(lat)超出合法范围({LAT_MIN:g}~{LAT_MAX:g}): {lat_val}"
            logger.error("GPS脏数据拦截: %s | payload=%r", err, payload)
            return False, err

        # 校验行驶状态 driving_status
        if "driving_status" in payload:
            raw_status = payload.get("driving_status")
            if not isinstance(raw_status, str) or not raw_status.strip():
                err = "行驶状态(driving_status)不能为空且必须为文本"
                logger.error("GPS脏数据拦截: %s | payload=%r", err, payload)
                return False, err
            status_val = raw_status.strip()
            if status_val not in ALLOWED_DRIVING_STATUSES:
                err = (
                    f"行驶状态(driving_status)值非法: {status_val!r}，"
                    f"允许值: {'/'.join(sorted(ALLOWED_DRIVING_STATUSES))}"
                )
                logger.error("GPS脏数据拦截: %s | payload=%r", err, payload)
                return False, err
            cleaned["driving_status"] = status_val
        else:
            cleaned["driving_status"] = "行驶中"

        cleaned["lng"] = round(lng_val, 6)
        cleaned["lat"] = round(lat_val, 6)
        return True, cleaned
    except Exception as exc:
        err = f"GPS 数据清洗过程发生异常: {exc}"
        logger.exception("GPS脏数据拦截(未预期异常): %s | payload=%r", err, payload)
        return False, "GPS 数据格式异常，请检查上报内容"


def _update_env_trend_cache(now: datetime, fallback_temp: float, fallback_humidity: float) -> None:
    """更新大屏看板温湿度趋势缓存 dashboard:env_trend（保留最近 12 个时间点）。"""
    try:
        warehouses = Warehouse.query.all()
        temps = [
            float(w.current_temp) for w in warehouses if w.current_temp is not None
        ]
        humidities = [
            float(w.current_humidity)
            for w in warehouses
            if w.current_humidity is not None
        ]
        avg_temp = round(sum(temps) / len(temps), 2) if temps else round(fallback_temp, 2)
        avg_humidity = (
            round(sum(humidities) / len(humidities), 2)
            if humidities
            else round(fallback_humidity, 2)
        )

        trend = cache.get("dashboard:env_trend")
        if not isinstance(trend, list):
            trend = []
        trend.append(
            {
                "time": now.strftime("%H:%M:%S"),
                "avg_temp": avg_temp,
                "avg_humidity": avg_humidity,
            }
        )
        cache.set("dashboard:env_trend", trend[-12:], ttl=86400)
    except Exception as exc:
        logger.warning("更新看板温湿度趋势缓存失败: %s", exc)


def process_iot_data(payload: Any) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """
    执行 IoT 数据全流程：
    1. 严格清洗（失败不写库，返回错误原因）
    2. 写入 MySQL 快照（t_warehouse 及可选 t_grain_stock）
    3. 更新 utils.cache（warehouse:env:{id} 与 dashboard:env_trend）
    4. 延迟导入并调用预警引擎 evaluate_warehouse_metrics
    """
    is_valid, cleaned_or_err = clean_iot_payload(payload)
    if not is_valid:
        return False, str(cleaned_or_err)

    cleaned = cleaned_or_err
    assert isinstance(cleaned, dict)

    warehouse_id: int = cleaned["warehouse_id"]
    temp: float = cleaned["temp"]
    humidity: float = cleaned["humidity"]
    grain_type: Optional[str] = cleaned.get("grain_type")
    stock_val: Optional[float] = cleaned.get("stock")
    safe_threshold: Optional[float] = cleaned.get("safe_threshold")

    warehouse = db.session.get(Warehouse, warehouse_id)
    if warehouse is None:
        err = f"粮库不存在: warehouse_id={warehouse_id}"
        logger.error("IoT入库拦截: %s", err)
        return False, err

    now = datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    stock_record: Optional[GrainStock] = None

    try:
        warehouse.current_temp = Decimal(f"{temp:.2f}")
        warehouse.current_humidity = Decimal(f"{humidity:.2f}")

        if grain_type is not None and stock_val is not None:
            stock_record = GrainStock.query.filter_by(
                warehouse_id=warehouse_id, grain_type=grain_type
            ).first()
            if stock_record is not None:
                stock_record.quantity = Decimal(f"{stock_val:.2f}")
                if safe_threshold is not None:
                    stock_record.safe_threshold = Decimal(f"{safe_threshold:.2f}")
                stock_record.updated_at = now
            else:
                stock_record = GrainStock(
                    warehouse_id=warehouse_id,
                    grain_type=grain_type,
                    quantity=Decimal(f"{stock_val:.2f}"),
                    safe_threshold=(
                        Decimal(f"{safe_threshold:.2f}")
                        if safe_threshold is not None
                        else Decimal("0.00")
                    ),
                    updated_at=now,
                )
                db.session.add(stock_record)

        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.exception("IoT数据写入MySQL失败 (warehouse_id=%s): %s", warehouse_id, exc)
        return False, "IoT 数据入库失败，请稍后重试"

    # 同步更新大屏与实时缓存
    try:
        cache.set(
            f"warehouse:env:{warehouse_id}",
            {
                "warehouse_id": warehouse_id,
                "temp": temp,
                "humidity": humidity,
                "updated_at": now_str,
            },
            ttl=3600,
        )
    except Exception as exc:
        logger.warning("写入粮库实时环境缓存失败 (warehouse_id=%s): %s", warehouse_id, exc)

    _update_env_trend_cache(now, temp, humidity)

    # 触发风险预警引擎评估
    metrics: Dict[str, Any] = {
        "temp": temp,
        "humidity": humidity,
    }
    if stock_val is not None:
        metrics["stock"] = stock_val

    triggered_alerts = trigger_alert_engine(warehouse_id, metrics)

    # 预警引擎可能已更新粮库状态，重新读取最新状态字段
    try:
        db.session.refresh(warehouse)
    except Exception:
        pass

    result: Dict[str, Any] = {
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "temp": temp,
        "humidity": humidity,
        "warehouse_status": warehouse.status,
        "updated_at": now_str,
        "triggered_alerts": triggered_alerts,
        "triggered_count": len(triggered_alerts),
    }
    if stock_record is not None:
        result["stock"] = stock_record.to_dict()
    elif stock_val is not None:
        result["stock_value"] = stock_val

    return True, result


def process_gps_data(payload: Any) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """
    执行车辆 GPS 数据全流程：
    1. 严格清洗（失败不写库，返回错误原因）
    2. 更新 MySQL t_vehicle 定位与状态快照
    3. 写入 utils.cache（vehicle:gps:{plate_number}）
    """
    is_valid, cleaned_or_err = clean_gps_payload(payload)
    if not is_valid:
        return False, str(cleaned_or_err)

    cleaned = cleaned_or_err
    assert isinstance(cleaned, dict)

    vehicle_id: Optional[int] = cleaned.get("vehicle_id")
    plate_number: Optional[str] = cleaned.get("plate_number")
    lng: float = cleaned["lng"]
    lat: float = cleaned["lat"]
    driving_status: str = cleaned["driving_status"]

    vehicle: Optional[Vehicle] = None
    if vehicle_id is not None:
        vehicle = db.session.get(Vehicle, vehicle_id)
        if vehicle is None:
            err = f"车辆不存在: vehicle_id={vehicle_id}"
            logger.error("GPS入库拦截: %s", err)
            return False, err
    elif plate_number is not None:
        vehicle = Vehicle.query.filter_by(plate_number=plate_number).first()

    now = datetime.now()
    try:
        if vehicle is None:
            assert plate_number is not None
            vehicle = Vehicle(
                plate_number=plate_number,
                lng=Decimal(f"{lng:.6f}"),
                lat=Decimal(f"{lat:.6f}"),
                driving_status=driving_status,
                updated_at=now,
            )
            db.session.add(vehicle)
        else:
            vehicle.lng = Decimal(f"{lng:.6f}")
            vehicle.lat = Decimal(f"{lat:.6f}")
            vehicle.driving_status = driving_status
            vehicle.updated_at = now

        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.exception("GPS数据写入MySQL失败: %s", exc)
        return False, "GPS 定位数据入库失败，请稍后重试"

    vehicle_dict = vehicle.to_dict()
    try:
        cache.set(f"vehicle:gps:{vehicle.plate_number}", vehicle_dict, ttl=3600)
    except Exception as exc:
        logger.warning(
            "写入车辆GPS缓存失败 (plate=%s): %s", vehicle.plate_number, exc
        )

    return True, {"vehicle": vehicle_dict}
