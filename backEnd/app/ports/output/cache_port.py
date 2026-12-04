"""Output port for cache-aside tracking storage (Redis or in-memory)."""

from typing import Protocol


class CachePort(Protocol):
    """Key-value cache contract with TTL support."""

    def get(self, key: str) -> str | None:
        """Retrieve a cached string payload or None on cache miss."""
        ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Store a string payload with expiration."""
        ...

    def delete(self, key: str) -> None:
        """Invalidate a cached entry."""
        ...
