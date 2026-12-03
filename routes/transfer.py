import csv
import io
import logging
from datetime import datetime
from decimal import Decimal
from typing import Dict

from flask import Blueprint, Response, g, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from extensions import db
from models.business import TransferRequest
from models.monitor import GrainStock, Warehouse
from services.transfer_service import (
    TransferBusinessError,
    _notify_stock_alert_engine,
    _parse_decimal,
    _parse_int,
    cancel_transfer_order,
    create_transfer_order,
    format_stock_item,
    get_dashboard_overview,
    list_transfer_orders,
    query_unified_logs,
    update_transfer_order,
)
from utils.decorators import audit_log, role_required
from utils.response import fail, ok

logger = logging.getLogger(__name__)

transfer_bp = Blueprint("transfer", __name__)


# ============================================================================
# 1. 首页综合监控看板聚合接口
# ============================================================================
@transfer_bp.route("/dashboard/overview", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def dashboard_overview():
    """获取综合监控首页聚合数据（按角色执行粮库数据隔离）。"""
    data = get_dashboard_overview(
        role=g.current_role,
        current_warehouse_id=g.current_warehouse_id,
    )
    return ok(data=data, msg="success")


# ============================================================================
# 2. 粮食库存管理接口
# ============================================================================
@transfer_bp.route("/stocks", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def get_stocks():
    """查询粮食库存列表，支持 warehouse_id / grain_type / keyword 筛选，wh 仅看本仓。"""
    role = g.current_role
    current_wh_id = g.current_warehouse_id

    raw_wh_id = request.args.get("warehouse_id")
    grain_type = (request.args.get("grain_type") or "").strip()
    keyword = (request.args.get("keyword") or "").strip()

    try:
        req_wh_id = _parse_int(raw_wh_id, "warehouse_id", required=False)
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    query = GrainStock.query.join(Warehouse, GrainStock.warehouse_id == Warehouse.id).filter(
        Warehouse.is_active.is_(True)
    )

    if role == "wh":
        if current_wh_id is None:
            return ok(data={"items": [], "total": 0, "below_safe_count": 0})
        if req_wh_id is not None and req_wh_id != current_wh_id:
            return ok(data={"items": [], "total": 0, "below_safe_count": 0})
        query = query.filter(GrainStock.warehouse_id == current_wh_id)
    elif req_wh_id is not None:
        query = query.filter(GrainStock.warehouse_id == req_wh_id)

    if grain_type:
        query = query.filter(GrainStock.grain_type == grain_type)

    stocks = query.order_by(GrainStock.warehouse_id.asc(), GrainStock.id.asc()).all()

    # 统计所涉及粮库的总库存量以准确计算库容使用率，并聚合各粮库分品种的调拨调用批次
    from models.business import TransferOrder

    wh_ids = {s.warehouse_id for s in stocks}
    wh_stock_sum: Dict[int, float] = {}
    batches_by_key: Dict[tuple, list] = {}
    if wh_ids:
        all_wh_stocks = GrainStock.query.filter(
            GrainStock.warehouse_id.in_(wh_ids)
        ).all()
        for st in all_wh_stocks:
            wh_stock_sum[st.warehouse_id] = wh_stock_sum.get(
                st.warehouse_id, 0.0
            ) + float(st.quantity or 0)

        related_orders = (
            TransferOrder.query.filter(
                db.or_(
                    TransferOrder.from_warehouse_id.in_(wh_ids),
                    TransferOrder.to_warehouse_id.in_(wh_ids),
                )
            )
            .order_by(TransferOrder.created_at.desc(), TransferOrder.id.desc())
            .all()
        )
        for order in related_orders:
            batch_no = f"TR{int(order.id):06d}"
            created_str = (
                order.created_at.strftime("%Y-%m-%d %H:%M:%S")
                if order.created_at
                else ""
            )
            creator_name = (
                (order.creator.real_name or order.creator.username)
                if order.creator
                else ""
            )
            from_name = (
                order.from_warehouse.name
                if order.from_warehouse
                else f"粮库#{order.from_warehouse_id}"
            )
            to_name = (
                order.to_warehouse.name
                if order.to_warehouse
                else f"粮库#{order.to_warehouse_id}"
            )
            if order.from_warehouse_id in wh_ids:
                k_out = (order.from_warehouse_id, order.grain_type)
                batches_by_key.setdefault(k_out, []).append(
                    {
                        "order_id": order.id,
                        "batch_no": batch_no,
                        "direction": "调出",
                        "counterparty": to_name,
                        "quantity": float(order.quantity or 0),
                        "status": order.status,
                        "creator_name": creator_name,
                        "created_at": created_str,
                    }
                )
            if order.to_warehouse_id in wh_ids:
                k_in = (order.to_warehouse_id, order.grain_type)
                batches_by_key.setdefault(k_in, []).append(
                    {
                        "order_id": order.id,
                        "batch_no": batch_no,
                        "direction": "调入",
                        "counterparty": from_name,
                        "quantity": float(order.quantity or 0),
                        "status": order.status,
                        "creator_name": creator_name,
                        "created_at": created_str,
                    }
                )

    kw_tokens = [tok.strip().lower() for tok in keyword.split() if tok.strip()]
    items = []
    for st in stocks:
        item = format_stock_item(
            st,
            warehouse=st.warehouse,
            wh_total_qty=wh_stock_sum.get(st.warehouse_id, 0.0),
        )
        item["warehouse_code"] = f"WH{int(st.warehouse_id):04d}"
        st_batches = batches_by_key.get((st.warehouse_id, st.grain_type), [])
        item["batches"] = st_batches
        item["batch_count"] = len(st_batches)
        item["latest_batch"] = st_batches[0] if st_batches else None
        if kw_tokens:
            # 仅检索主要相关字段：粮库编号、所属粮库名、粮食品种、关联调用批次号（避免命中对端粮库名等次要字段）
            batch_codes = " ".join(b["batch_no"] for b in st_batches if b.get("batch_no"))
            hay = " ".join(
                str(v)
                for v in (
                    item.get("warehouse_code"),
                    item.get("warehouse_name"),
                    item.get("grain_type"),
                    batch_codes,
                )
                if v
            ).lower()
            if not all(tok in hay for tok in kw_tokens):
                continue
        items.append(item)

    below_safe_count = sum(1 for item in items if item["is_below_safe"])
    return ok(
        data={
            "items": items,
            "total": len(items),
            "below_safe_count": below_safe_count,
        },
        msg="success",
    )


@transfer_bp.route("/stocks", methods=["POST"])
@role_required("wh")
@audit_log("新增粮库库存")
def create_stock():
    """新增粮库分品种库存记录（wh 仅能操作本仓，校验 quantity/safe_threshold >= 0）。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    role = g.current_role
    current_wh_id = g.current_warehouse_id

    try:
        if role == "wh":
            if current_wh_id is None:
                return fail(msg="当前仓管员账号未绑定管辖粮库", code=403)
            raw_wh_id = payload.get("warehouse_id")
            if raw_wh_id is None or (isinstance(raw_wh_id, str) and not raw_wh_id.strip()):
                wh_id = current_wh_id
            else:
                wh_id = _parse_int(raw_wh_id, "粮库ID")
                if wh_id != current_wh_id:
                    return fail(msg="仓管员仅能操作本管辖粮库的库存", code=403)
        else:
            wh_id = _parse_int(payload.get("warehouse_id"), "粮库ID")

        grain_type = payload.get("grain_type")
        if grain_type is None or not str(grain_type).strip():
            raise TransferBusinessError("缺少必填参数：粮食品种", code=400)
        grain_type_str = str(grain_type).strip()
        if len(grain_type_str) > 50:
            raise TransferBusinessError("粮食品种长度不能超过50个字符", code=400)

        quantity = _parse_decimal(
            payload.get("quantity"), "库存数量", allow_zero=True, required=True
        )
        safe_threshold = _parse_decimal(
            payload.get("safe_threshold", 0),
            "安全阈值",
            allow_zero=True,
            required=False,
        )
        if safe_threshold is None:
            safe_threshold = Decimal("0.00")
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    warehouse = db.session.get(Warehouse, wh_id)
    if warehouse is None or not warehouse.is_active:
        return fail(msg="指定的粮库不存在或已停用", code=400)

    if warehouse.capacity is not None and Decimal(str(warehouse.capacity)) > Decimal("0"):
        cap_dec = Decimal(str(warehouse.capacity))
        if safe_threshold > cap_dec:
            return fail(
                msg=f"安全下限不能超过所属粮库总库容（{cap_dec:,.2f} 吨）",
                code=400,
            )

    existing = GrainStock.query.filter_by(
        warehouse_id=wh_id, grain_type=grain_type_str
    ).first()
    if existing is not None:
        return fail(
            msg=f"粮库「{warehouse.name}」已存在「{grain_type_str}」库存记录，请使用编辑接口更新",
            code=400,
        )

    stock = GrainStock(
        warehouse_id=wh_id,
        grain_type=grain_type_str,
        quantity=quantity,
        safe_threshold=safe_threshold,
        updated_at=datetime.now(),
    )
    try:
        db.session.add(stock)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail(msg="该粮库对应品种的库存记录已存在", code=400)
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("新增库存失败: %s", exc)
        return fail(msg="新增库存失败，请稍后重试", code=500)

    _notify_stock_alert_engine(wh_id, float(stock.quantity))
    return ok(data=format_stock_item(stock, warehouse=warehouse), msg="库存记录创建成功")


@transfer_bp.route("/stocks/<int:stock_id>", methods=["PUT"])
@role_required("wh")
@audit_log("更新粮库库存")
def update_stock(stock_id: int):
    """更新粮库分品种库存量与安全阈值（wh 仅能操作本仓，校验 quantity/safe_threshold >= 0）。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    stock = db.session.get(GrainStock, stock_id)
    if stock is None:
        return fail(msg="库存记录不存在", code=404)

    role = g.current_role
    current_wh_id = g.current_warehouse_id
    if role == "wh" and stock.warehouse_id != current_wh_id:
        return fail(msg="仓管员仅能修改本管辖粮库的库存", code=403)

    try:
        target_wh_id = stock.warehouse_id
        if "warehouse_id" in payload and payload.get("warehouse_id") is not None:
            parsed_wh_id = _parse_int(payload.get("warehouse_id"), "粮库ID")
            if role == "wh" and parsed_wh_id != current_wh_id:
                return fail(msg="仓管员无权将库存转移至其他粮库", code=403)
            if db.session.get(Warehouse, parsed_wh_id) is None:
                return fail(msg="指定的粮库不存在", code=400)
            target_wh_id = parsed_wh_id

        target_grain_type = stock.grain_type
        if "grain_type" in payload and payload.get("grain_type") is not None:
            gt = str(payload.get("grain_type")).strip()
            if not gt:
                raise TransferBusinessError("粮食品种不能为空", code=400)
            if len(gt) > 50:
                raise TransferBusinessError("粮食品种长度不能超过50个字符", code=400)
            target_grain_type = gt

        new_quantity = stock.quantity
        if "quantity" in payload:
            new_quantity = _parse_decimal(
                payload.get("quantity"), "库存数量", allow_zero=True, required=True
            )

        new_safe_threshold = stock.safe_threshold
        if "safe_threshold" in payload:
            new_safe_threshold = _parse_decimal(
                payload.get("safe_threshold"),
                "安全阈值",
                allow_zero=True,
                required=True,
            )
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    target_wh = db.session.get(Warehouse, target_wh_id)
    if target_wh is None or not target_wh.is_active:
        return fail(msg="所属粮库不存在或已停用，禁止修改库存", code=400)
    if target_wh.capacity is not None and Decimal(str(target_wh.capacity)) > Decimal("0"):
        cap_dec = Decimal(str(target_wh.capacity))
        if Decimal(str(new_safe_threshold)) > cap_dec:
            return fail(
                msg=f"安全下限不能超过所属粮库总库容（{cap_dec:,.2f} 吨）",
                code=400,
            )

    if target_wh_id != stock.warehouse_id or target_grain_type != stock.grain_type:
        duplicate = GrainStock.query.filter(
            GrainStock.warehouse_id == target_wh_id,
            GrainStock.grain_type == target_grain_type,
            GrainStock.id != stock.id,
        ).first()
        if duplicate is not None:
            return fail(
                msg=f"目标粮库已存在「{target_grain_type}」库存记录，无法重复设置",
                code=400,
            )

    stock.warehouse_id = target_wh_id
    stock.grain_type = target_grain_type
    stock.quantity = new_quantity
    stock.safe_threshold = new_safe_threshold
    stock.updated_at = datetime.now()

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail(msg="该粮库对应品种的库存记录已存在", code=400)
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("更新库存失败 (stock_id=%s): %s", stock_id, exc)
        return fail(msg="更新库存失败，请稍后重试", code=500)

    _notify_stock_alert_engine(stock.warehouse_id, float(stock.quantity))
    return ok(data=format_stock_item(stock), msg="库存更新成功")


@transfer_bp.route("/stocks/<int:stock_id>/movement", methods=["POST"])
@role_required("wh")
@audit_log("登记粮库出入库")
def post_stock_movement(stock_id: int):
    """粮库负责人登记本库入库或出库，审计记录保留方向、数量和原因。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    stock = db.session.get(GrainStock, stock_id)
    if stock is None:
        return fail(msg="库存记录不存在", code=404)
    if stock.warehouse_id != g.current_warehouse_id:
        return fail(msg="粮库负责人仅能登记所辖粮库的出入库", code=403)
    if stock.warehouse is None or not stock.warehouse.is_active:
        return fail(msg="所辖粮库已停用，禁止登记出入库", code=400)

    movement_type = str(payload.get("movement_type") or "").strip().upper()
    if movement_type not in ("IN", "OUT"):
        return fail(msg="出入库类型仅支持 IN 或 OUT", code=400)
    try:
        quantity = _parse_decimal(payload.get("quantity"), "出入库数量", allow_zero=False)
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)
    if quantity is None or quantity <= 0:
        return fail(msg="出入库数量必须大于 0", code=400)

    remark = str(payload.get("remark") or "").strip()
    if not remark:
        return fail(msg="请填写出入库原因", code=400)
    if len(remark) > 500:
        return fail(msg="出入库原因不能超过 500 个字符", code=400)

    current_quantity = Decimal(str(stock.quantity))
    if movement_type == "OUT" and quantity > current_quantity:
        return fail(msg=f"库存不足，当前库存为 {current_quantity:.2f} 吨", code=400)

    new_quantity = current_quantity + quantity if movement_type == "IN" else current_quantity - quantity
    stock.quantity = new_quantity.quantize(Decimal("0.01"))
    stock.updated_at = datetime.now()
    try:
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("登记出入库失败 (stock_id=%s): %s", stock_id, exc)
        return fail(msg="出入库登记失败，请稍后重试", code=500)

    _notify_stock_alert_engine(stock.warehouse_id, float(stock.quantity))
    return ok(
        data={
            "stock": format_stock_item(stock),
            "movement_type": movement_type,
            "quantity": float(quantity),
            "remark": remark,
        },
        msg="入库登记成功" if movement_type == "IN" else "出库登记成功",
    )


# ============================================================================
# 3. 粮食应急调拨管理接口
# ============================================================================
@transfer_bp.route("/transfers/requests", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def get_transfer_requests():
    """查询转运申请；粮库负责人只能查看本库发起的补库申请。"""
    query = TransferRequest.query
    if g.current_role == "wh":
        query = query.filter(
            TransferRequest.to_warehouse_id == g.current_warehouse_id
        )

    status = (request.args.get("status") or "").strip()
    if status and status not in ("all", "全部"):
        if status not in ("待审批", "已批准", "已驳回"):
            return fail(msg="申请状态筛选参数不合法", code=400)
        query = query.filter(TransferRequest.status == status)

    items = [
        item.to_dict()
        for item in query.order_by(
            TransferRequest.created_at.desc(), TransferRequest.id.desc()
        ).all()
    ]
    return ok(data={"items": items, "total": len(items)}, msg="success")


@transfer_bp.route("/transfers/requests", methods=["POST"])
@role_required("wh")
@audit_log("提交粮库补库申请")
def post_transfer_request():
    """粮库负责人提交本库补库申请，目标仓由登录账号绑定信息确定。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)
    if g.current_warehouse_id is None or g.current_user_id is None:
        return fail(msg="当前粮库负责人未绑定有效粮库", code=403)

    warehouse = db.session.get(Warehouse, g.current_warehouse_id)
    if warehouse is None or not warehouse.is_active:
        return fail(msg="所辖粮库不存在或已停用", code=403)

    grain_type = str(payload.get("grain_type") or "").strip()
    if not grain_type or len(grain_type) > 50:
        return fail(msg="粮食品种不能为空且长度不能超过 50 个字符", code=400)
    try:
        quantity = _parse_decimal(payload.get("quantity"), "申请数量")
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)
    assert quantity is not None

    pending = TransferRequest.query.filter_by(
        to_warehouse_id=g.current_warehouse_id,
        grain_type=grain_type,
        status="待审批",
    ).first()
    if pending is not None:
        return fail(msg="该粮食品种已有待审批申请，请勿重复提交", code=400)

    transfer_request = TransferRequest(
        from_warehouse_id=None,
        to_warehouse_id=g.current_warehouse_id,
        grain_type=grain_type,
        quantity=quantity,
        status="待审批",
        creator_id=g.current_user_id,
        created_at=datetime.now(),
    )
    try:
        db.session.add(transfer_request)
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("保存转运申请失败: %s", exc)
        return fail(msg="申请提交失败，请稍后重试", code=500)

    return ok(data=transfer_request.to_dict(), msg="转运申请已提交，等待全局调度员审批")


@transfer_bp.route("/transfers/requests/<int:request_id>/approve", methods=["POST"])
@role_required("dispatch")
@audit_log("审批通过粮库补库申请")
def approve_transfer_request(request_id: int):
    """审批申请并在同一事务内生成调拨单、扣减来源库存和绑定承运车辆。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    try:
        from_warehouse_id = _parse_int(
            payload.get("from_warehouse_id"), "供粮粮库ID"
        )
        vehicle_id = _parse_int(payload.get("vehicle_id"), "车辆ID", required=False)
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    transfer_request = (
        db.session.query(TransferRequest)
        .filter_by(id=request_id)
        .with_for_update()
        .first()
    )
    if transfer_request is None:
        return fail(msg="转运申请不存在", code=404)
    if transfer_request.status != "待审批":
        return fail(msg="该转运申请已处理，不能重复审批", code=400)
    if from_warehouse_id == transfer_request.to_warehouse_id:
        return fail(msg="供粮粮库与申请粮库不能相同", code=400)

    review_note = str(payload.get("review_note") or "").strip()
    if len(review_note) > 500:
        return fail(msg="审批意见不能超过 500 个字符", code=400)

    try:
        order_data = create_transfer_order(
            from_warehouse_id=from_warehouse_id,
            to_warehouse_id=transfer_request.to_warehouse_id,
            grain_type=transfer_request.grain_type,
            quantity=transfer_request.quantity,
            creator_id=g.current_user_id,
            vehicle_id=vehicle_id,
            transport_mode=payload.get("transport_mode"),
            role=g.current_role,
            current_warehouse_id=g.current_warehouse_id,
            commit=False,
        )
        transfer_request.from_warehouse_id = from_warehouse_id
        transfer_request.status = "已批准"
        transfer_request.reviewer_id = g.current_user_id
        transfer_request.order_id = order_data["id"]
        transfer_request.review_note = review_note or None
        transfer_request.reviewed_at = datetime.now()
        db.session.commit()
    except TransferBusinessError as exc:
        db.session.rollback()
        return fail(msg=exc.message, code=exc.code)
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("审批转运申请失败 (request_id=%s): %s", request_id, exc)
        return fail(msg="审批失败，申请与调拨单均未保存", code=500)

    if order_data.get("remaining_from_stock") is not None:
        _notify_stock_alert_engine(from_warehouse_id, order_data["remaining_from_stock"])
    return ok(
        data={"request": transfer_request.to_dict(), "order": order_data},
        msg="申请已批准并生成调拨单",
    )


@transfer_bp.route("/transfers/requests/<int:request_id>/reject", methods=["POST"])
@role_required("dispatch")
@audit_log("驳回粮库补库申请")
def reject_transfer_request(request_id: int):
    """驳回粮库补库申请并保留审批人、时间与原因。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)
    review_note = str(payload.get("review_note") or "").strip()
    if not review_note:
        return fail(msg="驳回申请时必须填写原因", code=400)
    if len(review_note) > 500:
        return fail(msg="驳回原因不能超过 500 个字符", code=400)

    transfer_request = (
        db.session.query(TransferRequest)
        .filter_by(id=request_id)
        .with_for_update()
        .first()
    )
    if transfer_request is None:
        return fail(msg="转运申请不存在", code=404)
    if transfer_request.status != "待审批":
        return fail(msg="该转运申请已处理，不能重复驳回", code=400)

    transfer_request.status = "已驳回"
    transfer_request.reviewer_id = g.current_user_id
    transfer_request.review_note = review_note
    transfer_request.reviewed_at = datetime.now()
    db.session.commit()
    return ok(data=transfer_request.to_dict(), msg="转运申请已驳回")


@transfer_bp.route("/transfers", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def get_transfers():
    """查询应急调拨单列表（wh 仅看涉及本仓的调拨单）。"""
    try:
        items = list_transfer_orders(
            role=g.current_role,
            current_warehouse_id=g.current_warehouse_id,
            status=request.args.get("status"),
            warehouse_id=request.args.get("warehouse_id"),
            grain_type=request.args.get("grain_type"),
            keyword=request.args.get("keyword"),
            transport_mode=request.args.get("transport_mode"),
            direction=request.args.get("direction"),
            from_warehouse_id=request.args.get("from_warehouse_id"),
            to_warehouse_id=request.args.get("to_warehouse_id"),
        )
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    return ok(data={"items": items, "total": len(items)}, msg="success")


@transfer_bp.route("/transfers", methods=["POST"])
@role_required("dispatch")
@audit_log("创建应急调拨单")
def post_transfer():
    """创建应急调拨单（事务内悲观锁防超卖扣减库存）。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    if g.current_user_id is None:
        return fail(msg="未识别当前操作人身份，请重新登录", code=401)

    try:
        order_data = create_transfer_order(
            from_warehouse_id=payload.get("from_warehouse_id"),
            to_warehouse_id=payload.get("to_warehouse_id"),
            grain_type=payload.get("grain_type"),
            quantity=payload.get("quantity"),
            creator_id=g.current_user_id,
            vehicle_id=payload.get("vehicle_id"),
            transport_mode=payload.get("transport_mode"),
            role=g.current_role,
            current_warehouse_id=g.current_warehouse_id,
        )
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    return ok(data=order_data, msg="调拨单创建成功")


@transfer_bp.route("/transfers/<int:order_id>", methods=["PUT"])
@role_required("dispatch", "wh")
@audit_log("更新应急调拨单")
def put_transfer(order_id: int):
    """更新调拨单状态或承运车辆（发车仅限调出粮库管理员，签收支持调入粮库管理员或调度员）。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="请求体必须为有效 JSON 对象", code=400)

    try:
        order_data = update_transfer_order(
            order_id=order_id,
            data=payload,
            role=g.current_role,
            current_warehouse_id=g.current_warehouse_id,
        )
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    return ok(data=order_data, msg="调拨单更新成功")


@transfer_bp.route("/transfers/<int:order_id>/cancel", methods=["POST"])
@role_required("dispatch")
@audit_log("作废应急调拨单")
def post_cancel_transfer(order_id: int):
    """作废调拨单并在事务内悲观锁回补调出粮库库存、释放绑定车辆。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return fail(msg="作废时必须填写原因", code=400)
    reason = str(payload.get("reason") or "").strip()
    if not reason:
        return fail(msg="作废时必须填写原因", code=400)
    if len(reason) > 500:
        return fail(msg="作废原因不能超过 500 个字符", code=400)

    try:
        order_data = cancel_transfer_order(
            order_id=order_id,
            role=g.current_role,
            current_warehouse_id=g.current_warehouse_id,
        )
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    order_data["cancel_reason"] = reason
    return ok(data=order_data, msg="调拨单已作废，库存已回补")


# ============================================================================
# 4. 综合日志检索与 CSV 导出接口
# ============================================================================
@transfer_bp.route("/logs", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def get_logs():
    """统一归集查询操作日志/告警/库存/调拨日志（按时间倒序，wh 本仓隔离）。"""
    try:
        items = query_unified_logs(
            role=g.current_role,
            current_warehouse_id=g.current_warehouse_id,
            current_user_id=g.current_user_id,
            current_username=g.current_username,
            log_type=request.args.get("log_type"),
            start_time=request.args.get("start_time"),
            end_time=request.args.get("end_time"),
            keyword=request.args.get("keyword"),
        )
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    return ok(data={"items": items, "total": len(items)}, msg="success")


@transfer_bp.route("/logs/export", methods=["GET"])
@role_required("admin", "dispatch", "wh")
def export_logs_csv():
    """复用综合日志检索函数导出含 UTF-8 BOM 的真实可下载 .csv 文件流。"""
    try:
        items = query_unified_logs(
            role=g.current_role,
            current_warehouse_id=g.current_warehouse_id,
            current_user_id=g.current_user_id,
            current_username=g.current_username,
            log_type=request.args.get("log_type"),
            start_time=request.args.get("start_time"),
            end_time=request.args.get("end_time"),
            keyword=request.args.get("keyword"),
        )
    except TransferBusinessError as exc:
        return fail(msg=exc.message, code=exc.code)

    buffer = io.StringIO()
    # 写入 UTF-8 BOM，确保 Excel 打开中文 CSV 不乱码
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(["日志ID", "日志类型", "操作人", "操作动作", "目标对象", "执行结果", "记录时间"])

    for item in items:
        writer.writerow(
            [
                item.get("id", ""),
                item.get("log_type", ""),
                item.get("operator", ""),
                item.get("action", ""),
                item.get("target", ""),
                item.get("result", ""),
                item.get("created_at") or "",
            ]
        )

    csv_bytes = buffer.getvalue().encode("utf-8")
    return Response(
        csv_bytes,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="grain_shield_logs.csv"',
            "Cache-Control": "no-cache",
        },
    )
