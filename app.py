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


def _ensure_compat_schema(app: Flask) -> None:
    """应用仅执行可重复的增量扩展，不重建或覆盖任何现有业务表。"""
    from models.business import TransferRequest

    with app.app_context():
        inspector = inspect(db.engine)
        if not inspector.has_table("t_warehouse"):
            # 新环境由 init.sql/部署脚本负责初始建表，不能在半初始化状态下创建业务表。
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
