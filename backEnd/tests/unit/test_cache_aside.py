"""Tests for Redis Cache-Aside pattern and invalidation on order updates (US-08)."""

from fastapi.testclient import TestClient

from app.adapters.cache.in_memory_cache_adapter import InMemoryCacheAdapter
from app.adapters.cache.redis_cache_adapter import RedisCacheAdapter
from app.adapters.persistence.in_memory_order_repository import InMemoryOrderRepository
from app.config import Settings
from app.domain.value_objects.tracking_code import TrackingCode
from app.main import create_app


class SpyOrderRepository(InMemoryOrderRepository):
    """Repository wrapper counting public tracking DB lookups."""

    def __init__(self) -> None:
        super().__init__()
        self.tracking_lookups = 0

    def get_by_tracking_code(self, tracking_code: TrackingCode):
        self.tracking_lookups += 1
        return super().get_by_tracking_code(tracking_code)


def test_public_tracking_uses_cache_aside_and_invalidates_on_status_change() -> None:
    repo = SpyOrderRepository()
    cache = InMemoryCacheAdapter()
    client = TestClient(
        create_app(
            settings=Settings(app_env="test"),
            order_repository=repo,
            cache=cache,
        )
    )
    headers = {"X-Tenant-ID": "tienda-cache-01"}

    created = client.post(
        "/api/v1/orders",
        json={
            "recipient_name": "Miguel Torres",
            "recipient_phone": "3112223344",
            "street": "Calle 5 # 38-25",
            "city": "Cali",
            "neighborhood": "San Fernando",
            "package_description": "Teclado mecánico",
            "weight_kg": 1.1,
        },
        headers=headers,
    ).json()
    code = created["tracking_code"]

    # First read: Cache MISS -> hits repository once
    first = client.get(f"/api/v1/public/track/{code}")
    assert first.status_code == 200
    assert first.headers["X-Cache"] == "MISS"
    assert first.json()["status"] == "CREATED"
    assert repo.tracking_lookups == 1

    # Second read: Cache HIT -> does NOT hit repository
    second = client.get(f"/api/v1/public/track/{code}")
    assert second.status_code == 200
    assert second.headers["X-Cache"] == "HIT"
    assert second.json()["status"] == "CREATED"
    assert repo.tracking_lookups == 1

    # Status update invalidates Redis/cache key immediately
    patch_res = client.patch(
        f"/api/v1/orders/{created['id']}/status",
        json={"status": "IN_TRANSIT"},
        headers=headers,
    )
    assert patch_res.status_code == 200

    # Next read after update: Cache MISS -> refreshes updated status from repository
    third = client.get(f"/api/v1/public/track/{code}")
    assert third.status_code == 200
    assert third.headers["X-Cache"] == "MISS"
    assert third.json()["status"] == "IN_TRANSIT"
    assert repo.tracking_lookups == 2


def test_public_tracking_handles_unknown_or_invalid_code() -> None:
    client = TestClient(create_app(settings=Settings(app_env="test")))

    assert client.get("/api/v1/public/track/INVALID").status_code == 422
    assert client.get("/api/v1/public/track/DF-AAAA2222").status_code == 404


def test_redis_adapter_fails_open_when_redis_is_unreachable() -> None:
    adapter = RedisCacheAdapter(host="127.0.0.1", port=1, socket_timeout=0.05)
    assert adapter.get("track:DF-AAAA2222") is None
    adapter.set("track:DF-AAAA2222", "{}", ttl_seconds=60)
    adapter.delete("track:DF-AAAA2222")
