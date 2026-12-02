import json
import logging
import threading
import time
from typing import Any, Optional

from config import Config

logger = logging.getLogger(__name__)


def _serialize(value: Any) -> str:
    """将缓存值统一序列化为字符串，确保 Redis 与本地内存模式行为一致。"""
    if isinstance(value, bool):
        return json.dumps(value)
    if isinstance(value, (int, float, str)):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def _deserialize(raw: Optional[str]) -> Any:
    """尝试反序列化 JSON 对象/列表/布尔值，普通数字与文本保持原样或可解析形态。"""
    if raw is None:
        return None
    if not isinstance(raw, str):
        return raw
    stripped = raw.strip()
    if not stripped:
        return raw
    if stripped[0] in ("{", "[") or stripped in ("true", "false", "null"):
        try:
            return json.loads(stripped)
        except (ValueError, TypeError):
            return raw
    return raw


class MemoryCache:
    """线程安全的本地内存字典缓存，支持 TTL 自动过期。"""

    def __init__(self, key_prefix: str = ""):
        self._store: dict[str, tuple[str, Optional[float]]] = {}
        self._lock = threading.RLock()
        self._prefix = key_prefix

    def _full_key(self, key: str) -> str:
        return f"{self._prefix}{key}"

    def _is_expired(self, expire_at: Optional[float]) -> bool:
        return expire_at is not None and time.monotonic() >= expire_at

    def _purge_if_expired(self, full_key: str) -> bool:
        item = self._store.get(full_key)
        if item is None:
            return True
        _, expire_at = item
        if self._is_expired(expire_at):
            self._store.pop(full_key, None)
            return True
        return False

    def get(self, key: str, default: Any = None) -> Any:
        full_key = self._full_key(key)
        with self._lock:
            if self._purge_if_expired(full_key):
                return default
            raw_val, _ = self._store[full_key]
            return _deserialize(raw_val)

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        full_key = self._full_key(key)
        expire_at: Optional[float] = None
        if ttl is not None:
            if ttl <= 0:
                self.delete(key)
                return True
            expire_at = time.monotonic() + float(ttl)
        with self._lock:
            self._store[full_key] = (_serialize(value), expire_at)
        return True

    def incr(self, key: str, amount: int = 1, ttl: Optional[int] = None) -> int:
        full_key = self._full_key(key)
        with self._lock:
            expired_or_missing = self._purge_if_expired(full_key)
            if expired_or_missing:
                current_val = 0
                expire_at = (
                    time.monotonic() + float(ttl)
                    if ttl is not None and ttl > 0
                    else None
                )
            else:
                raw_val, expire_at = self._store[full_key]
                try:
                    current_val = int(raw_val)
                except (ValueError, TypeError) as exc:
                    raise ValueError(f"缓存键 '{key}' 的值 '{raw_val}' 无法自增") from exc
                if ttl is not None and ttl > 0 and expire_at is None:
                    expire_at = time.monotonic() + float(ttl)

            new_val = current_val + int(amount)
            self._store[full_key] = (str(new_val), expire_at)
            return new_val

    def delete(self, key: str) -> int:
        full_key = self._full_key(key)
        with self._lock:
            return 1 if self._store.pop(full_key, None) is not None else 0

    def exists(self, key: str) -> bool:
        full_key = self._full_key(key)
        with self._lock:
            return not self._purge_if_expired(full_key)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class RedisCache:
    """基于 redis-py 的缓存实现，与 MemoryCache 保持相同接口。"""

    def __init__(
        self,
        host: str,
        port: int,
        db: int = 0,
        password: Optional[str] = None,
        key_prefix: str = "",
        socket_timeout: float = 2.0,
    ):
        import redis  # 延迟导入，无 Redis 环境时可降级

        self._prefix = key_prefix
        self._client = redis.Redis(
            host=host,
            port=port,
            db=db,
            password=password,
            decode_responses=True,
            socket_connect_timeout=socket_timeout,
            socket_timeout=socket_timeout,
        )
        # 启动探活，失败则由外层无缝降级为内存字典模式
        self._client.ping()

    def _full_key(self, key: str) -> str:
        return f"{self._prefix}{key}"

    def get(self, key: str, default: Any = None) -> Any:
        raw = self._client.get(self._full_key(key))
        if raw is None:
            return default
        return _deserialize(raw)

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        full_key = self._full_key(key)
        serialized = _serialize(value)
        if ttl is not None:
            if ttl <= 0:
                self._client.delete(full_key)
                return True
            return bool(self._client.set(full_key, serialized, ex=int(ttl)))
        return bool(self._client.set(full_key, serialized))

    def incr(self, key: str, amount: int = 1, ttl: Optional[int] = None) -> int:
        full_key = self._full_key(key)
        new_val = int(self._client.incrby(full_key, int(amount)))
        if ttl is not None and ttl > 0 and self._client.ttl(full_key) == -1:
            self._client.expire(full_key, int(ttl))
        return new_val

    def delete(self, key: str) -> int:
        return int(self._client.delete(self._full_key(key)))

    def exists(self, key: str) -> bool:
        return bool(self._client.exists(self._full_key(key)))

    def clear(self) -> None:
        if self._prefix:
            keys = list(self._client.scan_iter(match=f"{self._prefix}*"))
            if keys:
                self._client.delete(*keys)
        else:
            self._client.flushdb()


class CacheManager:
    """统一缓存代理，根据 USE_REDIS 开关自动切换 Redis 或本地内存字典。"""

    def __init__(self):
        self._backend: Any = MemoryCache(key_prefix=Config.REDIS_KEY_PREFIX)
        self._mode: str = "memory"
        self.configure(
            use_redis=Config.USE_REDIS,
            host=Config.REDIS_HOST,
            port=Config.REDIS_PORT,
            db=Config.REDIS_DB,
            password=Config.REDIS_PASSWORD,
            key_prefix=Config.REDIS_KEY_PREFIX,
            socket_timeout=Config.REDIS_SOCKET_TIMEOUT,
        )

    def init_app(self, app) -> None:
        self.configure(
            use_redis=app.config.get("USE_REDIS", False),
            host=app.config.get("REDIS_HOST", "127.0.0.1"),
            port=app.config.get("REDIS_PORT", 6379),
            db=app.config.get("REDIS_DB", 0),
            password=app.config.get("REDIS_PASSWORD"),
            key_prefix=app.config.get("REDIS_KEY_PREFIX", "grain_shield:"),
            socket_timeout=app.config.get("REDIS_SOCKET_TIMEOUT", 2.0),
        )

    def configure(
        self,
        use_redis: bool = False,
        host: str = "127.0.0.1",
        port: int = 6379,
        db: int = 0,
        password: Optional[str] = None,
        key_prefix: str = "grain_shield:",
        socket_timeout: float = 2.0,
    ) -> None:
        if use_redis:
            try:
                self._backend = RedisCache(
                    host=host,
                    port=port,
                    db=db,
                    password=password,
                    key_prefix=key_prefix,
                    socket_timeout=socket_timeout,
                )
                self._mode = "redis"
                logger.info("缓存已初始化为 Redis 模式 (%s:%s/%s)", host, port, db)
                return
            except Exception as exc:
                logger.warning(
                    "Redis 连接失败 (%s)，自动降级为本地内存字典缓存模式", exc
                )

        self._backend = MemoryCache(key_prefix=key_prefix)
        self._mode = "memory"

    @property
    def mode(self) -> str:
        return self._mode

    def get(self, key: str, default: Any = None) -> Any:
        return self._backend.get(key, default=default)

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        return self._backend.set(key, value, ttl=ttl)

    def incr(self, key: str, amount: int = 1, ttl: Optional[int] = None) -> int:
        return self._backend.incr(key, amount=amount, ttl=ttl)

    def delete(self, key: str) -> int:
        return self._backend.delete(key)

    def exists(self, key: str) -> bool:
        return self._backend.exists(key)

    def clear(self) -> None:
        self._backend.clear()


cache = CacheManager()


# 模块级便捷方法，供业务层直接导入使用
def get(key: str, default: Any = None) -> Any:
    return cache.get(key, default=default)


def set(key: str, value: Any, ttl: Optional[int] = None) -> bool:
    return cache.set(key, value, ttl=ttl)


def incr(key: str, amount: int = 1, ttl: Optional[int] = None) -> int:
    return cache.incr(key, amount=amount, ttl=ttl)


def delete(key: str) -> int:
    return cache.delete(key)


def exists(key: str) -> bool:
    return cache.exists(key)


# 兼容别名
cache_get = get
cache_set = set
cache_incr = incr
cache_delete = delete
cache_exists = exists
