from datetime import datetime
from typing import Any, Dict, Optional

from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


def _fmt_dt(dt: Optional[datetime]) -> Optional[str]:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


class SystemUser(db.Model):
    """1. 系统用户表 (t_system_user)"""

    __tablename__ = "t_system_user"
    __table_args__ = (
        db.CheckConstraint(
            "role IN ('admin', 'dispatch', 'wh')", name="ck_system_user_role"
        ),
        db.CheckConstraint(
            "(role = 'wh' AND warehouse_id IS NOT NULL) OR (role <> 'wh' AND warehouse_id IS NULL)",
            name="ck_system_user_wh_binding",
        ),
        {"comment": "系统用户表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    real_name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), nullable=False, comment="admin/dispatch/wh")
    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("t_warehouse.id", ondelete="SET NULL"),
        nullable=True,
        comment="所属粮库ID，仅wh角色非空",
    )
    status = db.Column(db.SmallInteger, nullable=False, default=1, comment="1启用/0禁用")
    created_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, server_default=db.func.now()
    )

    warehouse = db.relationship("Warehouse", backref=db.backref("managers", lazy="dynamic"))

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password, method="pbkdf2:sha256")

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "real_name": self.real_name,
            "role": self.role,
            "warehouse_id": self.warehouse_id,
            "status": self.status,
            "created_at": _fmt_dt(self.created_at),
        }


class ApiConfig(db.Model):
    """11. 外部数据源配置表 (t_api_config)"""

    __tablename__ = "t_api_config"
    __table_args__ = (
        db.CheckConstraint(
            "connection_status IN ('NORMAL', 'DISCONNECTED')",
            name="ck_api_config_conn_status",
        ),
        {"comment": "外部数据源接口配置表"},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    api_name = db.Column(
        db.String(50), nullable=False, unique=True, comment="气象/交通/IoT/GPS"
    )
    base_url = db.Column(db.String(255), nullable=False)
    api_key = db.Column(db.String(255), nullable=False, default="")
    pull_interval_sec = db.Column(db.Integer, nullable=False, default=60)
    connection_status = db.Column(
        db.String(20), nullable=False, default="NORMAL", comment="NORMAL/DISCONNECTED"
    )
    last_sync_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self, mask_key: bool = True) -> Dict[str, Any]:
        display_key = self.api_key
        if mask_key and display_key and len(display_key) > 6:
            display_key = f"{display_key[:3]}***{display_key[-3:]}"
        return {
            "id": self.id,
            "api_name": self.api_name,
            "base_url": self.base_url,
            "api_key": display_key,
            "pull_interval_sec": self.pull_interval_sec,
            "connection_status": self.connection_status,
            "last_sync_at": _fmt_dt(self.last_sync_at),
        }


class AuditLog(db.Model):
    """12. 操作审计日志表 (t_audit_log)"""

    __tablename__ = "t_audit_log"
    __table_args__ = ({"comment": "系统操作审计日志表"},)

    id = db.Column(
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id = db.Column(db.Integer, nullable=True, index=True)
    username = db.Column(db.String(50), nullable=True, index=True)
    role = db.Column(db.String(20), nullable=True)
    action = db.Column(db.String(100), nullable=False, index=True)
    endpoint = db.Column(db.String(255), nullable=False)
    params = db.Column(db.Text, nullable=True)
    result = db.Column(db.String(500), nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
        server_default=db.func.now(),
        index=True,
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "role": self.role,
            "action": self.action,
            "endpoint": self.endpoint,
            "params": self.params,
            "result": self.result,
            "created_at": _fmt_dt(self.created_at),
        }
