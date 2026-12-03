import json
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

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


class TransportRoute(db.Model):
    """6b. 供应链运输干线表 (t_transport_route)"""

    __tablename__ = "t_transport_route"
    __table_args__ = (
        db.CheckConstraint(
            "mode IN ('海运', '铁路', '公路')",
            name="ck_transport_route_mode",
        ),
        db.CheckConstraint(
            "level IN ('国级', '省级', '市县级')",
            name="ck_transport_route_level",
        ),
        db.CheckConstraint(
            "status IN ('NORMAL', 'CONGESTED', 'BLOCKED')",
            name="ck_transport_route_status",
        ),
        db.CheckConstraint(
            "base_hours >= 0",
            name="ck_transport_route_base_hours_nonneg",
        ),
        {"comment": "北粮南运海陆运输干线表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    route_name = db.Column(db.String(120), nullable=False, index=True, comment="干线/航线名称")
    mode = db.Column(db.String(20), nullable=False, index=True, comment="运输方式: 海运/铁路/公路")
    level = db.Column(db.String(20), nullable=False, index=True, comment="线路级别: 国级/省级/市县级")
    start_node = db.Column(db.String(100), nullable=False, comment="起点节点名称")
    end_node = db.Column(db.String(100), nullable=False, comment="终点节点名称")
    path_coords = db.Column(db.Text, nullable=False, comment="JSON经纬度坐标数组")
    pass_regions = db.Column(
        db.String(500),
        nullable=False,
        default="",
        comment="逗号分隔的途经省/市/县/海域名称",
    )
    status = db.Column(
        db.String(20),
        nullable=False,
        default="NORMAL",
        index=True,
        comment="干线状态: NORMAL/CONGESTED/BLOCKED",
    )
    base_hours = db.Column(
        db.Numeric(8, 2),
        nullable=False,
        default=0,
        comment="基础运输耗时(小时)",
    )
    risk_source = db.Column(db.String(255), nullable=True, comment="当前风险来源说明")

    def parsed_coords(self) -> List[List[float]]:
        """将 path_coords JSON 字符串解析为经纬度二维数组。"""
        if not self.path_coords:
            return []
        try:
            data = json.loads(self.path_coords)
            if isinstance(data, list):
                return data
        except (TypeError, ValueError):
            pass
        return []

    def parsed_pass_regions(self) -> List[str]:
        """将逗号分隔的途经区域解析为去空白列表。"""
        if not self.pass_regions:
            return []
        return [item.strip() for item in self.pass_regions.split(",") if item.strip()]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "route_name": self.route_name,
            "mode": self.mode,
            "level": self.level,
            "start_node": self.start_node,
            "end_node": self.end_node,
            "path_coords": self.parsed_coords(),
            "pass_regions": self.pass_regions,
            "pass_regions_list": self.parsed_pass_regions(),
            "status": self.status,
            "base_hours": _to_float(self.base_hours),
            "risk_source": self.risk_source,
        }


class RegionRisk(db.Model):
    """6c. 陆域/海域气象风险表 (t_region_risk)"""

    __tablename__ = "t_region_risk"
    __table_args__ = (
        db.CheckConstraint(
            "region_type IN ('PROVINCE', 'CITY', 'COUNTY', 'SEA', 'SUB_SEA')",
            name="ck_region_risk_type",
        ),
        db.CheckConstraint(
            "risk_level IN ('无', '黄', '橙', '红')",
            name="ck_region_risk_level",
        ),
        {"comment": "陆域与海域气象风险状态表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    region_name = db.Column(db.String(100), nullable=False, index=True, comment="区域/海域名称")
    parent_region = db.Column(db.String(100), nullable=True, index=True, comment="上级区域名称")
    region_type = db.Column(
        db.String(20),
        nullable=False,
        index=True,
        comment="区域类型: PROVINCE/CITY/COUNTY/SEA/SUB_SEA",
    )
    risk_type = db.Column(
        db.String(30),
        nullable=False,
        default="无",
        comment="气象风险类型: 台风/暴雨/大雾/暴雪/大风/无",
    )
    risk_level = db.Column(
        db.String(10),
        nullable=False,
        default="无",
        comment="预警等级: 无/黄/橙/红",
    )
    risk_desc = db.Column(db.String(500), nullable=True, comment="风险详情描述")
    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false(),
        index=True,
        comment="风险是否处于激活状态",
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "region_name": self.region_name,
            "parent_region": self.parent_region,
            "region_type": self.region_type,
            "risk_type": self.risk_type,
            "risk_level": self.risk_level,
            "risk_desc": self.risk_desc,
            "is_active": bool(self.is_active),
        }
