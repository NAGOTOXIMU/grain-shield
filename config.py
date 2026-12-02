import os
from datetime import timedelta
from urllib.parse import quote_plus

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def _str_to_bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Grain Shield 全局应用配置。"""

    # Flask 基础配置
    APP_NAME = "Grain Shield 粮食供应链网络风险预警系统"
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
    DEBUG = _str_to_bool(os.getenv("FLASK_DEBUG"), default=False)
    TEMPLATES_AUTO_RELOAD = _str_to_bool(
        os.getenv("TEMPLATES_AUTO_RELOAD"), default=False
    )
    JSON_AS_ASCII = False

    # MySQL 8.0 数据库配置（数据库名：grain_shield；本地可改用 SQLALCHEMY_DATABASE_URI 指定 SQLite）
    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DB = os.getenv("MYSQL_DB", "grain_shield")

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "SQLALCHEMY_DATABASE_URI",
        (
            f"mysql+pymysql://{quote_plus(MYSQL_USER)}:{quote_plus(MYSQL_PASSWORD)}"
            f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}?charset=utf8mb4"
        ),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = _str_to_bool(os.getenv("SQLALCHEMY_ECHO"), default=False)
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
    }

    # JWT 鉴权配置
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-me-jwt-secret-key-at-least-32-bytes")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.getenv("JWT_EXPIRE_HOURS", "12"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"

    # 缓存配置：默认关闭 Redis，使用本地内存字典模拟（含 TTL 过期逻辑）
    USE_REDIS = _str_to_bool(os.getenv("USE_REDIS"), default=False)
    REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD") or None
    REDIS_KEY_PREFIX = os.getenv("REDIS_KEY_PREFIX", "grain_shield:")
    REDIS_SOCKET_TIMEOUT = float(os.getenv("REDIS_SOCKET_TIMEOUT", "2.0"))

    # APScheduler 定时调度器配置
    SCHEDULER_ENABLED = _str_to_bool(os.getenv("SCHEDULER_ENABLED"), default=True)
    SCHEDULER_TIMEZONE = os.getenv("SCHEDULER_TIMEZONE", "Asia/Shanghai")

    # 外部接口请求默认超时时间（秒）
    EXTERNAL_API_TIMEOUT = float(os.getenv("EXTERNAL_API_TIMEOUT", "5.0"))


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    USE_REDIS = False
    SCHEDULER_ENABLED = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URI", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = {}


class ProductionConfig(Config):
    DEBUG = False


CONFIG_MAP = {
    "default": Config,
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
