from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from extensions import db


def _fmt_dt(dt: Optional[datetime]) -> Optional[str]:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _to_float(val: Optional[Decimal]) -> Optional[float]:
    return float(val) if val is not None else None


class AlertRule(db.Model):
    """7. 风险预警规则表 (t_alert_rule)"""

    __tablename__ = "t_alert_rule"
    __table_args__ = (
        db.CheckConstraint(
            "category IN ('temp', 'humidity', 'stock', 'weather', 'road')",
            name="ck_alert_rule_category",
        ),
        db.CheckConstraint(
            "operator IN ('>', '<', '>=', '<=', '=')", name="ck_alert_rule_operator"
        ),
        db.CheckConstraint(
            "risk_level IN ('高', '中', '低')", name="ck_alert_rule_risk_level"
        ),
        db.CheckConstraint("trigger_count >= 1", name="ck_alert_rule_trigger_count"),
        db.CheckConstraint("duration_min >= 0", name="ck_alert_rule_duration_min"),
        {"comment": "风险预警规则配置表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    rule_name = db.Column(db.String(100), nullable=False, unique=True)
    category = db.Column(
        db.String(20), nullable=False, comment="temp/humidity/stock/weather/road"
    )
    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="为空表示全域生效",
    )
    operator = db.Column(db.String(10), nullable=False, comment=">/< />=/<=/=")
    threshold = db.Column(db.Numeric(12, 2), nullable=False)
    risk_level = db.Column(db.String(10), nullable=False, comment="高/中/低")
    trigger_count = db.Column(
        db.Integer, nullable=False, default=1, comment="连续超标次数N"
    )
    duration_min = db.Column(
        db.Integer, nullable=False, default=0, comment="持续分钟M"
    )
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)

    warehouse = db.relationship("Warehouse", backref=db.backref("alert_rules", lazy="dynamic"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "rule_name": self.rule_name,
            "category": self.category,
            "warehouse_id": self.warehouse_id,
            "operator": self.operator,
            "threshold": _to_float(self.threshold),
            "risk_level": self.risk_level,
            "trigger_count": self.trigger_count,
            "duration_min": self.duration_min,
            "is_enabled": bool(self.is_enabled),
        }


class RiskAlert(db.Model):
    """8. 风险告警工单表 (t_risk_alert)"""

    __tablename__ = "t_risk_alert"
    __table_args__ = (
        db.CheckConstraint(
            "risk_level IN ('高', '中', '低')", name="ck_risk_alert_level"
        ),
        db.CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED')", name="ck_risk_alert_status"
        ),
        {"comment": "风险告警工单表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_id = db.Column(
        db.Integer,
        db.ForeignKey("t_alert_rule.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_type = db.Column(db.String(50), nullable=False)
    risk_level = db.Column(db.String(10), nullable=False, comment="高/中/低")
    metric_value = db.Column(db.String(100), nullable=False)
    status = db.Column(
        db.String(20), nullable=False, default="PENDING", index=True, comment="PENDING/CONFIRMED"
    )
    handler_id = db.Column(
        db.Integer,
        db.ForeignKey("t_system_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    remark = db.Column(db.String(500), nullable=True)
    confirmed_at = db.Column(db.DateTime, nullable=True)
    last_remind_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        server_default=db.func.now(),
        index=True,
    )

    warehouse = db.relationship("Warehouse", backref=db.backref("risk_alerts", lazy="dynamic"))
    rule = db.relationship("AlertRule", backref=db.backref("risk_alerts", lazy="dynamic"))
    handler = db.relationship("SystemUser", foreign_keys=[handler_id])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "warehouse_id": self.warehouse_id,
            "rule_id": self.rule_id,
            "alert_type": self.alert_type,
            "risk_level": self.risk_level,
            "metric_value": self.metric_value,
            "status": self.status,
            "handler_id": self.handler_id,
            "remark": self.remark,
            "confirmed_at": _fmt_dt(self.confirmed_at),
            "last_remind_at": _fmt_dt(self.last_remind_at),
            "created_at": _fmt_dt(self.created_at),
        }


class Vehicle(db.Model):
    """9. 运输车辆表 (t_vehicle)"""

    __tablename__ = "t_vehicle"
    __table_args__ = ({"comment": "粮食运输车辆与实时GPS状态表"},)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plate_number = db.Column(db.String(20), nullable=False, unique=True, index=True)
    lng = db.Column(db.Numeric(10, 6), nullable=True)
    lat = db.Column(db.Numeric(10, 6), nullable=True)
    driving_status = db.Column(db.String(20), nullable=False, default="空闲")
    order_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "t_transfer_order.id",
            use_alter=True,
            name="fk_vehicle_order",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        server_default=db.func.now(),
    )

    current_order = db.relationship(
        "TransferOrder", foreign_keys=[order_id], post_update=True
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "plate_number": self.plate_number,
            "lng": _to_float(self.lng),
            "lat": _to_float(self.lat),
            "driving_status": self.driving_status,
            "order_id": self.order_id,
            "updated_at": _fmt_dt(self.updated_at),
        }


class TransferOrder(db.Model):
    """10. 粮食调拨订单表 (t_transfer_order)"""

    __tablename__ = "t_transfer_order"
    __table_args__ = (
        db.CheckConstraint("quantity > 0", name="ck_transfer_order_quantity_pos"),
        db.CheckConstraint(
            "from_warehouse_id <> to_warehouse_id",
            name="ck_transfer_order_diff_warehouse",
        ),
        db.CheckConstraint(
            "status IN ('待执行', '运输中', '已完成', '已作废')",
            name="ck_transfer_order_status",
        ),
        {"comment": "粮食应急调拨订单表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    from_warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    to_warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    grain_type = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)
    vehicle_id = db.Column(
        db.Integer,
        db.ForeignKey("t_vehicle.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status = db.Column(
        db.String(20),
        nullable=False,
        default="待执行",
        index=True,
        comment="待执行/运输中/已完成/已作废",
    )
    transport_mode = db.Column(
        db.String(20),
        nullable=False,
        default="自动匹配",
        server_default="自动匹配",
        comment="自动匹配/铁路/海运/公路",
    )
    creator_id = db.Column(
        db.Integer,
        db.ForeignKey("t_system_user.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        server_default=db.func.now(),
        index=True,
    )

    from_warehouse = db.relationship("Warehouse", foreign_keys=[from_warehouse_id])
    to_warehouse = db.relationship("Warehouse", foreign_keys=[to_warehouse_id])
    vehicle = db.relationship("Vehicle", foreign_keys=[vehicle_id])
    creator = db.relationship("SystemUser", foreign_keys=[creator_id])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "from_warehouse_id": self.from_warehouse_id,
            "to_warehouse_id": self.to_warehouse_id,
            "grain_type": self.grain_type,
            "quantity": _to_float(self.quantity),
            "vehicle_id": self.vehicle_id,
            "status": self.status,
            "transport_mode": self.transport_mode or "自动匹配",
            "creator_id": self.creator_id,
            "created_at": _fmt_dt(self.created_at),
        }


class TransferRequest(db.Model):
    """粮库负责人提交、全局调度员审批的转运申请。"""

    __tablename__ = "t_transfer_request"
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('待审批', '已批准', '已驳回')",
            name="ck_transfer_request_status",
        ),
        db.CheckConstraint(
            "from_warehouse_id IS NULL OR from_warehouse_id <> to_warehouse_id",
            name="ck_transfer_request_diff_warehouse",
        ),
        db.CheckConstraint(
            "quantity > 0", name="ck_transfer_request_quantity_pos"
        ),
        {"comment": "粮库转运申请及调度审批记录"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    from_warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    to_warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    grain_type = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="待审批", index=True)
    creator_id = db.Column(
        db.Integer,
        db.ForeignKey("t_system_user.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reviewer_id = db.Column(
        db.Integer,
        db.ForeignKey("t_system_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    order_id = db.Column(
        db.Integer,
        db.ForeignKey("t_transfer_order.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    review_note = db.Column(db.String(500), nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        server_default=db.func.now(),
        index=True,
    )
    reviewed_at = db.Column(db.DateTime, nullable=True)

    from_warehouse = db.relationship("Warehouse", foreign_keys=[from_warehouse_id])
    to_warehouse = db.relationship("Warehouse", foreign_keys=[to_warehouse_id])
    creator = db.relationship("SystemUser", foreign_keys=[creator_id])
    reviewer = db.relationship("SystemUser", foreign_keys=[reviewer_id])
    order = db.relationship("TransferOrder", foreign_keys=[order_id])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "from_warehouse_id": self.from_warehouse_id,
            "from_warehouse_name": self.from_warehouse.name if self.from_warehouse else "待调度",
            "to_warehouse_id": self.to_warehouse_id,
            "to_warehouse_name": self.to_warehouse.name if self.to_warehouse else "",
            "grain_type": self.grain_type,
            "quantity": _to_float(self.quantity),
            "status": self.status,
            "creator_id": self.creator_id,
            "creator_name": (
                (self.creator.real_name or self.creator.username)
                if self.creator
                else ""
            ),
            "reviewer_id": self.reviewer_id,
            "reviewer_name": (
                (self.reviewer.real_name or self.reviewer.username)
                if self.reviewer
                else ""
            ),
            "order_id": self.order_id,
            "review_note": self.review_note,
            "created_at": _fmt_dt(self.created_at),
            "reviewed_at": _fmt_dt(self.reviewed_at),
        }
