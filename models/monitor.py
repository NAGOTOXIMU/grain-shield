from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from extensions import db


def _fmt_dt(dt: Optional[datetime]) -> Optional[str]:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _to_float(val: Optional[Decimal]) -> Optional[float]:
    return float(val) if val is not None else None


class Warehouse(db.Model):
    """2. 粮库节点表 (t_warehouse)"""

    __tablename__ = "t_warehouse"
    __table_args__ = ({"comment": "粮库节点档案与实时环境表"},)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    lng = db.Column(db.Numeric(10, 6), nullable=False)
    lat = db.Column(db.Numeric(10, 6), nullable=False)
    capacity = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    type = db.Column(db.String(50), nullable=False)
    current_temp = db.Column(db.Numeric(5, 2), nullable=True)
    current_humidity = db.Column(db.Numeric(5, 2), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="NORMAL")
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    manager_name = db.Column(db.String(50), nullable=False)

    stocks = db.relationship(
        "GrainStock",
        back_populates="warehouse",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    road_links = db.relationship(
        "WarehouseRoad",
        back_populates="warehouse",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "address": self.address,
            "lng": _to_float(self.lng),
            "lat": _to_float(self.lat),
            "capacity": _to_float(self.capacity),
            "type": self.type,
            "current_temp": _to_float(self.current_temp),
            "current_humidity": _to_float(self.current_humidity),
            "status": self.status,
            "is_active": bool(self.is_active),
            "manager_name": self.manager_name,
        }


class GrainStock(db.Model):
    """3. 粮食库存表 (t_grain_stock)"""

    __tablename__ = "t_grain_stock"
    __table_args__ = (
        db.UniqueConstraint("warehouse_id", "grain_type", name="uk_warehouse_grain"),
        db.CheckConstraint("quantity >= 0", name="ck_grain_stock_quantity_nonneg"),
        db.CheckConstraint(
            "safe_threshold >= 0", name="ck_grain_stock_threshold_nonneg"
        ),
        {"comment": "粮库分品种库存表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    grain_type = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    safe_threshold = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        server_default=db.func.now(),
    )

    warehouse = db.relationship("Warehouse", back_populates="stocks")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "warehouse_id": self.warehouse_id,
            "grain_type": self.grain_type,
            "quantity": _to_float(self.quantity),
            "safe_threshold": _to_float(self.safe_threshold),
            "updated_at": _fmt_dt(self.updated_at),
        }


class WeatherAlert(db.Model):
    """4. 气象灾害预警表 (t_weather_alert)"""

    __tablename__ = "t_weather_alert"
    __table_args__ = (
        db.CheckConstraint("level IN ('红', '橙', '黄')", name="ck_weather_alert_level"),
        {"comment": "气象灾害预警信息表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    disaster_type = db.Column(db.String(50), nullable=False)
    level = db.Column(db.String(10), nullable=False, comment="红/橙/黄")
    region = db.Column(db.String(100), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    effective_time = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, server_default=db.func.now()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "disaster_type": self.disaster_type,
            "level": self.level,
            "region": self.region,
            "content": self.content,
            "effective_time": _fmt_dt(self.effective_time),
            "created_at": _fmt_dt(self.created_at),
        }


class RoadStatus(db.Model):
    """5. 道路通行路况表 (t_road_status)"""

    __tablename__ = "t_road_status"
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('畅通', '拥堵', '封闭')", name="ck_road_status_enum"
        ),
        {"comment": "干线道路通行状态表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    road_name = db.Column(db.String(100), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="畅通", comment="畅通/拥堵/封闭")
    severity = db.Column(db.Integer, nullable=False, default=0, comment="严重等级0-3")
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        server_default=db.func.now(),
    )

    warehouse_links = db.relationship(
        "WarehouseRoad",
        back_populates="road",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "road_name": self.road_name,
            "status": self.status,
            "severity": self.severity,
            "updated_at": _fmt_dt(self.updated_at),
        }


class WarehouseRoad(db.Model):
    """6. 粮库-道路多对多关联表 (t_warehouse_road)"""

    __tablename__ = "t_warehouse_road"
    __table_args__ = (
        db.UniqueConstraint("warehouse_id", "road_id", name="uk_warehouse_road"),
        {"comment": "粮库与周边干线道路关联表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    road_id = db.Column(
        db.Integer,
        db.ForeignKey("t_road_status.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    warehouse = db.relationship("Warehouse", back_populates="road_links")
    road = db.relationship("RoadStatus", back_populates="warehouse_links")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "warehouse_id": self.warehouse_id,
            "road_id": self.road_id,
        }
