"""Redis Cache-Aside adapter with graceful fallback on connection failure."""

import redis
from redis.exceptions import RedisError


class RedisCacheAdapter:
    """Implements CachePort backed by Redis with fail-open resilience."""

    def __init__(
        self,
        host: str = "redis",
        port: int = 6379,
        db: int = 0,
        socket_timeout: float = 0.5,
    ) -> None:
        self._client = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=True,
            socket_timeout=socket_timeout,
            socket_connect_timeout=socket_timeout,
        )

    def get(self, key: str) -> str | None:
        try:
            value = self._client.get(key)
            return str(value) if value is not None else None
        except RedisError:
            return None

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        try:
            self._client.setex(key, ttl_seconds, value)
        except RedisError:
            return

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except RedisError:
            return
