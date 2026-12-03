import atexit
import logging
import os
from typing import Any, Dict, Optional

from flask import Flask, make_response, render_template
from sqlalchemy import inspect, text
from werkzeug.exceptions import HTTPException

from config import CONFIG_MAP, Config
from extensions import db, jwt, scheduler
from routes import register_blueprints
from utils.cache import cache
from utils.response import fail, ok

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _register_jwt_callbacks() -> None:
    """统一 JWT 鉴权异常响应，全部返回清晰中文提示。"""

    @jwt.unauthorized_loader
    def _missing_token_callback(_reason: str):
        return fail(msg="未提供登录凭证，请先登录后再访问", code=401)

    @jwt.invalid_token_loader
    def _invalid_token_callback(_reason: str):
        return fail(msg="登录凭证无效或格式错误，请重新登录", code=401)

    @jwt.expired_token_loader
    def _expired_token_callback(_jwt_header: dict, _jwt_payload: dict):
        return fail(msg="登录凭证已过期，请重新登录", code=401)

    @jwt.revoked_token_loader
    def _revoked_token_callback(_jwt_header: dict, _jwt_payload: dict):
        return fail(msg="登录凭证已失效，请重新登录", code=401)

    @jwt.needs_fresh_token_loader
    def _fresh_token_callback(_jwt_header: dict, _jwt_payload: dict):
        return fail(msg="当前操作需要重新验证身份，请重新登录", code=401)


def _register_error_handlers(app: Flask) -> None:
    """全局异常捕获：400/401/403/404/500 统一返回清晰中文提示，不暴露堆栈。"""

    @app.errorhandler(400)
    def handle_400(_err):
        return fail(msg="请求参数错误，请检查输入数据格式", code=400)

    @app.errorhandler(401)
    def handle_401(_err):
        return fail(msg="身份未认证或登录已过期，请先登录", code=401)

    @app.errorhandler(403)
    def handle_403(_err):
        return fail(msg="权限不足，禁止访问该资源", code=403)

    @app.errorhandler(404)
    def handle_404(_err):
        return fail(msg="请求的接口或资源不存在", code=404)

    @app.errorhandler(405)
    def handle_405(_err):
        return fail(msg="当前接口不支持该 HTTP 请求方式", code=405)

    @app.errorhandler(500)
    def handle_500(err):
        db.session.rollback()
        app.logger.exception("服务器内部异常(500): %s", err)
        return fail(msg="服务器内部异常，请稍后重试", code=500)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code = err.code or 500
        status_messages = {
            400: "请求参数错误，请检查输入数据格式",
            401: "身份未认证或登录已过期，请先登录",
            403: "权限不足，禁止访问该资源",
            404: "请求的接口或资源不存在",
            405: "当前接口不支持该 HTTP 请求方式",
            409: "数据状态冲突，请刷新后重试",
            422: "请求参数校验未通过，请检查字段值",
            429: "请求过于频繁，请稍后再试",
            500: "服务器内部异常，请稍后重试",
        }
        msg = status_messages.get(code, "请求处理失败，请稍后重试")
        return fail(msg=msg, code=code)

    @app.errorhandler(Exception)
    def handle_unexpected_exception(err: Exception):
        db.session.rollback()
        app.logger.exception("未捕获系统异常: %s", err)
        return fail(msg="服务器内部异常，请稍后重试", code=500)


def _register_scheduler_jobs(app: Flask) -> None:
    """注册 APScheduler 后台定时任务（外部数据源拉取 + 告警超时提醒扫描）。"""
    from clients.external_api import pull_weather_and_traffic
    from services.alert_engine import scan_pending_alerts_timeout

    pull_interval = max(10, int(os.getenv("EXTERNAL_PULL_INTERVAL_SEC", "180")))
    remind_scan_interval = max(15, int(os.getenv("ALERT_REMIND_SCAN_INTERVAL_SEC", "60")))
    remind_timeout_min = max(1, int(os.getenv("ALERT_REMIND_TIMEOUT_MIN", "10")))

    scheduler.add_job(
        func=pull_weather_and_traffic,
        trigger="interval",
        seconds=pull_interval,
        args=[app],
        id="pull_weather_and_traffic",
        name="气象与交通外部接口定时拉取",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        func=scan_pending_alerts_timeout,
        trigger="interval",
        seconds=remind_scan_interval,
        args=[app, remind_timeout_min],
        id="scan_pending_alerts_timeout",
        name="待处理告警超时提醒定时扫描",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )


def _start_scheduler(app: Flask) -> None:
    """安全启动后台定时调度器，避免 Flask debug 重载器重复拉起。"""
    if not app.config.get("SCHEDULER_ENABLED", True):
        return
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return

    _register_scheduler_jobs(app)

    if not scheduler.running:
        scheduler.start()
        atexit.register(
            lambda: scheduler.shutdown(wait=False) if scheduler.running else None
        )
        logger.info(
            "APScheduler 后台定时调度器已启动，已挂载任务: %s",
            [job.id for job in scheduler.get_jobs()],
        )


def _bootstrap_empty_sqlite(app: Flask) -> None:
    """当直接启动服务且目标为全新空 SQLite 库时，自动建表并写入标准演示数据。"""
    from datetime import datetime
    from decimal import Decimal
    from models.business import AlertRule, RiskAlert, TransferOrder, Vehicle
    from models.monitor import GrainStock, RoadStatus, Warehouse, WarehouseRoad, WeatherAlert
    from models.system import ApiConfig, AuditLog, SystemUser

    db.create_all()
    if Warehouse.query.first() is not None:
        return

    now = datetime.now()
    warehouses = [
        Warehouse(id=1, name="中原郑州一号中心储备库", address="河南省郑州市中牟县官渡粮食物流园8号", lng=Decimal("114.018500"), lat=Decimal("34.718600"), capacity=Decimal("50000.00"), type="中央储备库", current_temp=Decimal("31.80"), current_humidity=Decimal("68.50"), status="WARNING", is_active=True, manager_name="张建国"),
        Warehouse(id=2, name="江淮合肥二号区域中转库", address="安徽省合肥市肥西县桃花工业园粮储路16号", lng=Decimal("117.168200"), lat=Decimal("31.792400"), capacity=Decimal("35000.00"), type="区域中转库", current_temp=Decimal("23.40"), current_humidity=Decimal("58.20"), status="NORMAL", is_active=True, manager_name="李明华"),
        Warehouse(id=3, name="松嫩哈尔滨三号国家储备库", address="黑龙江省哈尔滨市双城区新兴仓储大道22号", lng=Decimal("126.308400"), lat=Decimal("45.376100"), capacity=Decimal("60000.00"), type="中央储备库", current_temp=Decimal("18.60"), current_humidity=Decimal("52.00"), status="NORMAL", is_active=True, manager_name="王志强"),
    ]
    db.session.add_all(warehouses)
    db.session.flush()

    u_admin = SystemUser(id=1, username="admin", real_name="系统管理员", role="admin", warehouse_id=None, status=1, created_at=now)
    u_admin.set_password("admin123")
    u_dispatch = SystemUser(id=2, username="dispatch", real_name="全局调度员", role="dispatch", warehouse_id=None, status=1, created_at=now)
    u_dispatch.set_password("dispatch123")
    u_wh = SystemUser(id=3, username="wh", real_name="郑州库管理员", role="wh", warehouse_id=1, status=1, created_at=now)
    u_wh.set_password("wh123")
    db.session.add_all([u_admin, u_dispatch, u_wh])
    db.session.flush()

    db.session.add_all([
        GrainStock(id=1, warehouse_id=1, grain_type="小麦", quantity=Decimal("18500.00"), safe_threshold=Decimal("10000.00"), updated_at=now),
        GrainStock(id=2, warehouse_id=1, grain_type="玉米", quantity=Decimal("4200.00"), safe_threshold=Decimal("5000.00"), updated_at=now),
        GrainStock(id=3, warehouse_id=2, grain_type="稻谷", quantity=Decimal("14600.00"), safe_threshold=Decimal("8000.00"), updated_at=now),
        GrainStock(id=4, warehouse_id=2, grain_type="小麦", quantity=Decimal("9800.00"), safe_threshold=Decimal("6000.00"), updated_at=now),
        GrainStock(id=5, warehouse_id=3, grain_type="玉米", quantity=Decimal("24500.00"), safe_threshold=Decimal("12000.00"), updated_at=now),
        GrainStock(id=6, warehouse_id=3, grain_type="大豆", quantity=Decimal("15200.00"), safe_threshold=Decimal("8000.00"), updated_at=now),
    ])
    db.session.add_all([
        WeatherAlert(id=1, disaster_type="暴雨", level="红", region="河南省郑州市中牟县", content="预计未来6小时降水量将达100毫米以上，请重点做好防汛防潮。", effective_time=now, created_at=now),
        WeatherAlert(id=2, disaster_type="大风", level="橙", region="安徽省合肥市肥西县", content="预计未来12小时出现8至9级阵风，干线运粮车辆注意避险。", effective_time=now, created_at=now),
        WeatherAlert(id=3, disaster_type="暴雪", level="黄", region="黑龙江省哈尔滨市双城区", content="预计未来24小时降雪量达6毫米以上，注意高速通行安全。", effective_time=now, created_at=now),
    ])
    db.session.add_all([
        RoadStatus(id=1, road_name="G30连霍高速(郑州-开封段)", status="封闭", severity=3, updated_at=now),
        RoadStatus(id=2, road_name="G4京港澳高速(郑州南段)", status="拥堵", severity=2, updated_at=now),
        RoadStatus(id=3, road_name="G40沪陕高速(合肥西段)", status="畅通", severity=0, updated_at=now),
        RoadStatus(id=4, road_name="G1京哈高速(双城-哈尔滨段)", status="拥堵", severity=1, updated_at=now),
    ])
    db.session.flush()
    db.session.add_all([
        WarehouseRoad(id=1, warehouse_id=1, road_id=1),
        WarehouseRoad(id=2, warehouse_id=1, road_id=2),
        WarehouseRoad(id=3, warehouse_id=2, road_id=3),
        WarehouseRoad(id=4, warehouse_id=3, road_id=4),
    ])
    db.session.add_all([
        AlertRule(id=1, rule_name="全域粮仓高温高危预警", category="temp", warehouse_id=None, operator=">=", threshold=Decimal("30.00"), risk_level="高", trigger_count=3, duration_min=15, is_enabled=True),
        AlertRule(id=2, rule_name="全域粮仓高湿防霉预警", category="humidity", warehouse_id=None, operator=">=", threshold=Decimal("70.00"), risk_level="中", trigger_count=2, duration_min=20, is_enabled=True),
        AlertRule(id=3, rule_name="郑州一号库低库存安全预警", category="stock", warehouse_id=1, operator="<", threshold=Decimal("5000.00"), risk_level="中", trigger_count=1, duration_min=0, is_enabled=True),
        AlertRule(id=4, rule_name="重大气象灾害橙红色预警", category="weather", warehouse_id=None, operator=">=", threshold=Decimal("2.00"), risk_level="高", trigger_count=1, duration_min=0, is_enabled=True),
        AlertRule(id=5, rule_name="核心运粮干线封闭阻断预警", category="road", warehouse_id=None, operator=">=", threshold=Decimal("3.00"), risk_level="高", trigger_count=1, duration_min=10, is_enabled=True),
        AlertRule(id=6, rule_name="全域库容超额高危预警", category="stock", warehouse_id=None, operator=">=", threshold=Decimal("100.00"), risk_level="高", trigger_count=1, duration_min=0, is_enabled=True),
    ])
    db.session.add_all([
        ApiConfig(id=1, api_name="气象", base_url="https://api.weather.mock.local/v1/alerts", api_key="GS-WEATHER-KEY-2026", pull_interval_sec=300, connection_status="NORMAL", last_sync_at=now),
        ApiConfig(id=2, api_name="交通", base_url="https://api.traffic.mock.local/v1/roads", api_key="GS-TRAFFIC-KEY-2026", pull_interval_sec=180, connection_status="NORMAL", last_sync_at=now),
        ApiConfig(id=3, api_name="IoT", base_url="http://127.0.0.1:5000/api/v1/collect/iot", api_key="GS-IOT-TOKEN-2026", pull_interval_sec=30, connection_status="NORMAL", last_sync_at=now),
        ApiConfig(id=4, api_name="GPS", base_url="http://127.0.0.1:5000/api/v1/collect/gps", api_key="GS-GPS-TOKEN-2026", pull_interval_sec=15, connection_status="NORMAL", last_sync_at=now),
    ])
    db.session.flush()
    db.session.add_all([
        RiskAlert(id=1, warehouse_id=1, rule_id=1, alert_type="粮仓高温超标", risk_level="高", metric_value="31.8℃ (连续3次超限)", status="PENDING", created_at=now),
        RiskAlert(id=2, warehouse_id=1, rule_id=3, alert_type="玉米库存低于安全线", risk_level="中", metric_value="4200.00吨 < 5000.00吨", status="PENDING", created_at=now),
        RiskAlert(id=3, warehouse_id=1, rule_id=5, alert_type="周边干线高速封闭", risk_level="高", metric_value="G30连霍高速(郑州-开封段) 封闭", status="CONFIRMED", handler_id=2, remark="已通知在途车辆改道G4辅线", confirmed_at=now, created_at=now),
        RiskAlert(id=4, warehouse_id=2, rule_id=2, alert_type="仓房湿度偏高预警", risk_level="中", metric_value="72.4%", status="CONFIRMED", handler_id=2, remark="已开启除湿通风机组", confirmed_at=now, created_at=now),
    ])
    v1 = Vehicle(id=1, plate_number="豫A·88261", lng=Decimal("115.426800"), lat=Decimal("33.412900"), driving_status="行驶中", order_id=None, updated_at=now)
    v2 = Vehicle(id=2, plate_number="皖A·61905", lng=Decimal("117.168200"), lat=Decimal("31.792400"), driving_status="空闲", order_id=None, updated_at=now)
    v3 = Vehicle(id=3, plate_number="黑A·30918", lng=Decimal("126.308400"), lat=Decimal("45.376100"), driving_status="停靠", order_id=None, updated_at=now)
    db.session.add_all([v1, v2, v3])
    db.session.flush()
    db.session.add_all([
        TransferOrder(id=1, from_warehouse_id=2, to_warehouse_id=1, grain_type="玉米", quantity=Decimal("1200.00"), vehicle_id=1, status="运输中", creator_id=2, created_at=now),
        TransferOrder(id=2, from_warehouse_id=3, to_warehouse_id=1, grain_type="玉米", quantity=Decimal("1500.00"), vehicle_id=3, status="待执行", creator_id=2, created_at=now),
        TransferOrder(id=3, from_warehouse_id=1, to_warehouse_id=2, grain_type="小麦", quantity=Decimal("800.00"), vehicle_id=2, status="已完成", creator_id=2, created_at=now),
        TransferOrder(id=4, from_warehouse_id=2, to_warehouse_id=3, grain_type="稻谷", quantity=Decimal("500.00"), vehicle_id=None, status="已作废", creator_id=2, created_at=now),
    ])
    db.session.flush()
    v1.order_id = 1
    db.session.add(
        AuditLog(user_id=1, username="admin", role="admin", action="初始化本地演示库", endpoint="SYSTEM", params="{}", result="code=200, msg=success", created_at=now)
    )
    db.session.commit()
    _seed_supply_chain_defaults_if_empty(app)
    logger.info("检测到全新空 SQLite 数据库，已自动建表并写入演示数据（admin/dispatch/wh + 北粮南运干线与风险面）")


def _seed_supply_chain_defaults_if_empty(app: Flask) -> None:
    """
    当 t_transport_route 或 t_region_risk 为空时（全新冷启动或旧库升级），
    从 init.sql 中幂等导入北粮南运示范港口/产区粮仓、19 条海陆干线与 30 条气象风险记录。
    """
    import re
    from models.monitor import RegionRisk, TransportRoute, Warehouse

    need_routes = TransportRoute.query.first() is None
    need_risks = RegionRisk.query.first() is None
    need_hubs = Warehouse.query.filter(Warehouse.id.in_((10, 11, 12, 13))).first() is None
    if not (need_routes or need_risks or need_hubs):
        return

    init_sql_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "init.sql")
    if not os.path.isfile(init_sql_path):
        return

    try:
        with open(init_sql_path, "r", encoding="utf-8") as fp:
            raw_sql = fp.read()
    except OSError as exc:
        logger.warning("读取 init.sql 失败，跳过供应链演示数据补灌: %s", exc)
        return

    # 按分号拆出目标表的 INSERT 语句（去除纯注释行）
    cleaned_lines = [
        line for line in raw_sql.splitlines() if not line.lstrip().startswith("--")
    ]
    statements = [s.strip() for s in "\n".join(cleaned_lines).split(";") if s.strip()]

    target_patterns = []
    if need_hubs:
        target_patterns.append(r"^INSERT\s+INTO\s+`?t_warehouse`?\b[\s\S]*\b10\s*,")
        target_patterns.append(r"^INSERT\s+INTO\s+`?t_grain_stock`?\b[\s\S]*\b10\s*,")
    if need_routes:
        target_patterns.append(r"^INSERT\s+INTO\s+`?t_transport_route`?\b")
    if need_risks:
        target_patterns.append(r"^INSERT\s+INTO\s+`?t_region_risk`?\b")

    executed = 0
    try:
        with db.engine.begin() as conn:
            for stmt in statements:
                if any(re.search(pat, stmt, re.IGNORECASE) for pat in target_patterns):
                    sqlite_stmt = re.sub(
                        r"^INSERT\s+INTO\b",
                        "INSERT OR IGNORE INTO",
                        stmt,
                        count=1,
                        flags=re.IGNORECASE,
                    )
                    conn.exec_driver_sql(sqlite_stmt)
                    executed += 1
        if executed:
            logger.info("已自动幂等补灌北粮南运供应链基础数据（执行 %d 条 SQL）", executed)
    except Exception as exc:
        logger.warning("补灌供应链基础数据失败: %s", exc)


def _ensure_compat_schema(app: Flask) -> None:
    """应用仅执行可重复的增量扩展，不重建或覆盖任何现有业务表；空 SQLite 自动初始化演示库。"""
    from models.business import TransferRequest
    from models.monitor import RegionRisk, TransportRoute

    with app.app_context():
        inspector = inspect(db.engine)
        if not inspector.has_table("t_warehouse"):
            if db.engine.dialect.name == "sqlite":
                _bootstrap_empty_sqlite(app)
            # MySQL 等生产/外部库仍由 init.sql 负责初始建表，避免半初始化写入。
            return

        warehouse_columns = {
            column["name"] for column in inspector.get_columns("t_warehouse")
        }
        if "is_active" not in warehouse_columns:
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE t_warehouse "
                        "ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"
                    )
                )
            logger.info("已为 t_warehouse 增加 is_active 启停字段")

        if not inspector.has_table(TransferRequest.__tablename__):
            TransferRequest.__table__.create(bind=db.engine, checkfirst=True)
            logger.info("已创建转运申请表 t_transfer_request")

        if not inspector.has_table(TransportRoute.__tablename__):
            TransportRoute.__table__.create(bind=db.engine, checkfirst=True)
            logger.info("已创建运输干线表 t_transport_route")

        if not inspector.has_table(RegionRisk.__tablename__):
            RegionRisk.__table__.create(bind=db.engine, checkfirst=True)
            logger.info("已创建陆域/海域气象风险表 t_region_risk")

        if inspector.has_table("t_transfer_order"):
            order_columns = {
                column["name"] for column in inspector.get_columns("t_transfer_order")
            }
            if "transport_mode" not in order_columns:
                with db.engine.begin() as connection:
                    connection.execute(
                        text(
                            "ALTER TABLE t_transfer_order "
                            "ADD COLUMN transport_mode VARCHAR(20) NOT NULL DEFAULT '自动匹配'"
                        )
                    )
                logger.info("已为 t_transfer_order 增加 transport_mode 运输方式字段")

        if db.engine.dialect.name == "sqlite":
            _seed_supply_chain_defaults_if_empty(app)


def create_app(
    config_name: Optional[str] = None,
    config_override: Optional[Dict[str, Any]] = None,
) -> Flask:
    """Flask 应用工厂。"""
    app = Flask(__name__, template_folder="templates")

    cfg_key = config_name or os.getenv("FLASK_ENV", "default")
    cfg_cls = CONFIG_MAP.get(cfg_key, Config)
    app.config.from_object(cfg_cls)
    if config_override:
        app.config.update(config_override)

    # 确保 JSON 响应中的中文保持原文不转义
    app.json.ensure_ascii = False

    # 1. 初始化核心扩展
    db.init_app(app)
    jwt.init_app(app)
    cache.init_app(app)

    # 确保 12 张 ORM 模型加载到 SQLAlchemy metadata
    import models  # noqa: F401

    # 2. 注册 JWT 回调与全局异常捕获
    _register_jwt_callbacks()
    _register_error_handlers(app)

    # 3. 前端同源托管根路由（零跨域，禁止浏览器缓存旧版页面脚本）
    @app.route("/", methods=["GET"])
    def index():
        resp = make_response(render_template("index.html"))
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        resp.headers["Pragma"] = "no-cache"
        resp.headers["Expires"] = "0"
        return resp

    # 4. 公共底座健康检查接口
    @app.route("/api/v1/health", methods=["GET"])
    def health_check():
        return ok(
            data={
                "service": "grain_shield_backend",
                "status": "up",
                "cache_mode": cache.mode,
                "scheduler_running": scheduler.running,
                "scheduler_jobs": [job.id for job in scheduler.get_jobs()],
            },
            msg="success",
        )

    # 5. 注册全部业务模块蓝图
    register_blueprints(app)

    # 6. 启动定时调度器
    _start_scheduler(app)

    return app


app = create_app()

if __name__ == "__main__":
    # 仅在直接启动本地服务时执行安全的增量迁移，避免测试导入 app 时改动默认数据库。
    _ensure_compat_schema(app)
    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=app.config.get("DEBUG", False))
