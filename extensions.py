from apscheduler.schedulers.background import BackgroundScheduler
from flask_jwt_extended import JWTManager
from flask_sqlalchemy import SQLAlchemy

# 集中管理 Flask 第三方扩展实例，避免各业务模块间出现循环依赖
db = SQLAlchemy()
jwt = JWTManager()
scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
