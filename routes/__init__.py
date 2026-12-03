"""
控制层 (Controller / Blueprints) 统一注册入口。

集中挂载四个并行开发子模块到 `/api/v1/*`：
- 子任务 A (auth_sys_bp) : /api/v1/auth, /users, /warehouses, /rules, /sources
- 子任务 B (collect_bp)  : /api/v1/collect/iot, /gps, /simulate
- 子任务 C (alert_bp)    : /api/v1/alerts, /api/v1/alerts/<id>/confirm
- 子任务 D (transfer_bp) : /api/v1/dashboard/overview, /stocks, /transfers, /logs, /logs/export
"""

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """集中注册全部业务模块蓝图。"""
    from routes.alert import alert_bp
    from routes.auth_sys import auth_sys_bp
    from routes.collect import collect_bp
    from routes.supply_chain import supply_chain_bp
    from routes.transfer import transfer_bp

    app.register_blueprint(auth_sys_bp, url_prefix="/api/v1")
    app.register_blueprint(collect_bp, url_prefix="/api/v1/collect")
    app.register_blueprint(alert_bp, url_prefix="/api/v1/alerts")
    app.register_blueprint(transfer_bp, url_prefix="/api/v1")
    app.register_blueprint(supply_chain_bp, url_prefix="/api/v1/supply")
