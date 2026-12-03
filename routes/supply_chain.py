import logging

from flask import Blueprint, request

from services.supply_service import (
    SupplyBusinessError,
    get_supply_map_data,
    plan_supply_routes,
    search_supply_routes,
    simulate_region_risk,
)
from utils.decorators import audit_log
from utils.response import fail, ok

logger = logging.getLogger(__name__)

supply_chain_bp = Blueprint("supply_chain", __name__)


@supply_chain_bp.route("/map-data", methods=["GET"])
def supply_map_data():
    """
    获取全国/省/市/海域多层级供应链联动地图数据。
    允许未登录与已登录访问，支持参数：
    - level: national | province | city | sea（默认 national）
    - region: 省/市/海域名称
    """
    level = request.args.get("level", "national")
    region = request.args.get("region", "")
    try:
        data = get_supply_map_data(level=level, region=region)
    except SupplyBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)
    return ok(data=data, msg="success")


@supply_chain_bp.route("/routes/search", methods=["GET"])
def supply_routes_search():
    """
    智能路线检索接口：支持单地名、双端区间（如郑州 武汉）、仓管员本仓锚点（from_warehouse_id）
    以及运输方式与仅看调拨单过滤。
    """
    keyword = request.args.get("keyword", "")
    from_wh_id = request.args.get("from_warehouse_id")
    mode = request.args.get("mode", "")
    only_transfers = str(request.args.get("only_transfers", "")).strip().lower() in (
        "1",
        "true",
        "yes",
    )
    try:
        data = search_supply_routes(
            keyword=keyword,
            from_warehouse_id=from_wh_id,
            mode=mode,
            only_transfers=only_transfers,
        )
    except SupplyBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)
    return ok(data=data, msg="success")


@supply_chain_bp.route("/plan", methods=["POST"])
def supply_plan():
    """
    动态避险路径规划接口：结合实时气象风险面评估原方案与避险推荐方案，
    自动解析起止粮库 ID 供前端一键下单。
    """
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    try:
        data = plan_supply_routes(payload)
    except SupplyBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)
    return ok(data=data, msg="success")


@supply_chain_bp.route("/simulate-risk", methods=["POST"])
@audit_log("模拟区域气象风险")
def supply_simulate_risk():
    """
    演示专用：一键触发或解除东海强台风、产区暴雨或重置全部模拟气象风险。
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    try:
        data, msg = simulate_region_risk(payload)
    except SupplyBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)
    return ok(data=data, msg=msg)
