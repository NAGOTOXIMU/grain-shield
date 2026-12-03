# Grain Shield 粮食供应链网络风险预警系统

基于 Python Flask + SQLAlchemy + 单页地图前端的粮食供应链风险监控、库存预警与应急调拨管理系统。

## 快速启动

1. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```
2. 配置环境变量（参考 `.env.example` 创建 `.env`）：
   ```bash
   cp .env.example .env
   ```
   - 如使用 MySQL 8.0，先导入 `init.sql` 建表并填写 `.env` 中的 `MYSQL_*`；
   - 如使用本地 SQLite 快速演示，可在 `.env` 中设置 `SQLALCHEMY_DATABASE_URI=sqlite:///grain_shield_local.db`。
3. 启动服务（默认监听 `0.0.0.0:5000`）：
   ```bash
   python app.py
   ```
4. 运行接口自动化验收：
   ```bash
   python test_api.py
   ```

## 默认演示账号（`init.sql`）

- 系统管理员：`admin` / `admin123`
- 全局调度员：`dispatch` / `dispatch123`
- 粮库负责人：`wh` / `wh123`（默认绑定 1 号粮库）

## 文档索引

- 系统概述：[SYSTEM_OVERVIEW.md](./SYSTEM_OVERVIEW.md)
- 版本修改记录：[CHANGELOG.md](./CHANGELOG.md)
