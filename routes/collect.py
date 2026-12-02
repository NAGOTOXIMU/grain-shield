import logging
from datetime import datetime
from typing import Any, Dict, List

from flask import Blueprint, request

from extensions import db
from models.monitor import Warehouse, WeatherAlert
from services.cleaner_service import (
    process_gps_data,
    process_iot_data,
    trigger_alert_engine,
)
from utils.decorators import audit_log
from utils.response import fail, ok

logger = logging.getLogger(__name__)

# 由 coordinator 统一以 url_prefix="/api/v1/collect" 注册
collect_bp = Blueprint("collect", __name__)


@collect_bp.route("/iot", methods=["POST"])
def collect_iot():
    """IoT 仓房传感器数据采集与清洗入口。脏数据严格返回 HTTP 400。"""
    payload = request.get_json(silent=True)
    if payload is None:
        return fail("请求体不能为空且必须为合法 JSON 格式", code=400)

    success, data_or_err = process_iot_data(payload)
    if not success:
        return fail(str(data_or_err), code=400)

    return ok(data_or_err, msg="IoT数据采集与清洗成功")


@collect_bp.route("/gps", methods=["POST"])
def collect_gps():
    """运输车辆 GPS 实时定位数据采集与清洗入口。脏数据严格返回 HTTP 400。"""
    payload = request.get_json(silent=True)
    if payload is None:
        return fail("请求体不能为空且必须为合法 JSON 格式", code=400)

    success, data_or_err = process_gps_data(payload)
    if not success:
        return fail(str(data_or_err), code=400)

    return ok(data_or_err, msg="GPS定位数据采集与清洗成功")


@collect_bp.route("/simulate", methods=["POST"])
@audit_log("模拟数据采集演练")
def simulate_collect():
    """
    演示模拟触发接口：
    支持 query 或 JSON body 传入 mode（normal / storm / dirty）、warehouse_id（默认 1）、count（storm 默认 3）。
    """
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}

    raw_mode = body.get("mode") if "mode" in body else request.args.get("mode", "normal")
    mode = str(raw_mode or "normal").strip().lower()
    if mode not in ("normal", "storm", "dirty"):
        return fail("mode 参数无效，仅支持 normal / storm / dirty", code=400)

    raw_wh_id = (
        body.get("warehouse_id")
        if "warehouse_id" in body
        else request.args.get("warehouse_id", 1)
    )
    try:
        if isinstance(raw_wh_id, bool):
            raise ValueError("bool not allowed")
        warehouse_id = int(raw_wh_id)
        if warehouse_id <= 0:
            raise ValueError("must be positive")
    except (ValueError, TypeError):
        return fail("warehouse_id 参数无效，必须为正整数", code=400)

    default_count = 3 if mode == "storm" else 1
    raw_count = (
        body.get("count") if "count" in body else request.args.get("count", default_count)
    )
    try:
        if isinstance(raw_count, bool):
            raise ValueError("bool not allowed")
        count = int(raw_count)
        if count < 1 or count > 20:
            raise ValueError("out of range")
    except (ValueError, TypeError):
        return fail("count 参数无效，必须为 1~20 之间的整数", code=400)

    # 1. 脏数据清洗演练模式：构造空值、非数字乱码、物理超限等样本过清洗器验证全部拦截
    if mode == "dirty":
        dirty_samples: List[Dict[str, Any]] = [
            {
                "category": "空值/空串样本",
                "channel": "iot",
                "payload": {"warehouse_id": warehouse_id, "temp": None, "humidity": ""},
            },
            {
                "category": "非数字乱码/NaN样本",
                "channel": "iot",
                "payload": {"warehouse_id": warehouse_id, "temp": "abc", "humidity": "NaN"},
            },
            {
                "category": "物理超限样本",
                "channel": "iot",
                "payload": {"warehouse_id": warehouse_id, "temp": 999, "humidity": -10},
            },
            {
                "category": "负库存非法样本",
                "channel": "iot",
                "payload": {
                    "warehouse_id": warehouse_id,
                    "temp": 25.0,
                    "humidity": 55.0,
                    "grain_type": "小麦",
                    "quantity": -500,
                },
            },
            {
                "category": "GPS坐标越界样本",
                "channel": "gps",
                "payload": {
                    "plate_number": "豫A·88261",
                    "lng": 288.88,
                    "lat": -120.5,
                    "driving_status": "行驶中",
                },
            },
        ]

        rejected: List[Dict[str, Any]] = []
        accepted = 0
        for sample in dirty_samples:
            if sample["channel"] == "gps":
                passed, res = process_gps_data(sample["payload"])
            else:
                passed, res = process_iot_data(sample["payload"])

            if passed:
                accepted += 1
            else:
                rejected.append(
                    {
                        "category": sample["category"],
                        "channel": sample["channel"],
                        "payload": sample["payload"],
                        "reason": str(res),
                    }
                )

        return ok(
            {
                "mode": "dirty",
                "warehouse_id": warehouse_id,
                "total_samples": len(dirty_samples),
                "rejected": rejected,
                "rejected_count": len(rejected),
                "accepted": accepted,
            },
            msg="脏数据已全部拦截清洗",
        )

    # normal 与 storm 模式校验目标粮库存在
    warehouse = db.session.get(Warehouse, warehouse_id)
    if warehouse is None:
        return fail(f"粮库不存在: warehouse_id={warehouse_id}", code=400)

    # 2. 正常温湿度演练模式
    if mode == "normal":
        records: List[Dict[str, Any]] = []
        all_alerts: List[Dict[str, Any]] = []
        for idx in range(count):
            sample_payload = {
                "warehouse_id": warehouse_id,
                "temp": round(22.5 + idx * 0.1, 2),
                "humidity": round(55.0 + idx * 0.2, 2),
            }
            passed, res = process_iot_data(sample_payload)
            if not passed:
                return fail(str(res), code=400)
            assert isinstance(res, dict)
            records.append(res)
            all_alerts.extend(res.get("triggered_alerts", []))

        return ok(
            {
                "mode": "normal",
                "warehouse_id": warehouse_id,
                "warehouse_name": warehouse.name,
                "pushed_count": len(records),
                "records": records,
                "triggered_alerts": all_alerts,
                "triggered_count": len(all_alerts),
            },
            msg="正常温湿度数据模拟推送完成",
        )

    # 3. 极端暴雨+高温高湿演练模式：写入暴雨红色预警 + 连续推送 count 次高温高湿触发防抖告警
    now = datetime.now()
    weather_alert = WeatherAlert(
        disaster_type="暴雨",
        level="红",
        region=warehouse.address or warehouse.name,
        content=(
            f"【极端气象演练】{warehouse.name}所在区域发布暴雨红色预警，"
            f"预计未来3小时降水量超过100毫米，仓房温湿度显著升高，请立即启动应急响应。"
        ),
        effective_time=now,
        created_at=now,
    )
    try:
        db.session.add(weather_alert)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.exception("模拟写入暴雨红色气象预警失败: %s", exc)
        return fail("模拟写入气象预警记录失败", code=500)

    all_alerts = list(trigger_alert_engine(warehouse_id, {"weather": 3}))
    records = []
    for idx in range(count):
        sample_payload = {
            "warehouse_id": warehouse_id,
            "temp": round(36.5 + idx * 0.3, 2),
            "humidity": round(82.0 + idx * 1.0, 2),
        }
        passed, res = process_iot_data(sample_payload)
        if not passed:
            return fail(str(res), code=400)
        assert isinstance(res, dict)
        records.append(res)
        all_alerts.extend(res.get("triggered_alerts", []))

    return ok(
        {
            "mode": "storm",
            "warehouse_id": warehouse_id,
            "warehouse_name": warehouse.name,
            "weather_alert": weather_alert.to_dict(),
            "pushed_count": len(records),
            "records": records,
            "triggered_alerts": all_alerts,
            "triggered_count": len(all_alerts),
        },
        msg="极端暴雨与连续高温高湿模拟推送完成",
    )
