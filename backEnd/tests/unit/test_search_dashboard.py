"""Order search/pagination, dashboard KPIs, public tracking and CORS exposure."""

from datetime import UTC, datetime, timedelta

import pytest

from app.adapters.cache.in_memory_cache_adapter import InMemoryCacheAdapter
from app.adapters.persistence.in_memory_order_repository import InMemoryOrderRepository
from app.adapters.persistence.in_memory_user_repository import InMemoryUserRepository
from app.application.actor import Actor
from app.application.use_cases.dashboard import GetDashboardStatsUseCase
from app.application.use_cases.public_tracking import (
    GetPublicTrackingUseCase,
    tracking_cache_key,
)
from app.domain.entities.auth import UserRole
from app.domain.entities.order import (
    Address,
    DeliveryMethod,
    DeliveryProof,
    Order,
    OrderStatus,
    Recipient,
)
from app.domain.entities.user import User
from app.domain.exceptions import PermissionDeniedError
from app.domain.value_objects.tenant_id import TenantId
from tests.unit.support import bearer, create_order, make_client, merchant_with_courier

NOW = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)  # 15:00 in Colombia (UTC-5)
TENANT = TenantId("moda-cali")


def test_search_filters_and_paginates_with_total_count() -> None:
    client = make_client()
    admin, _, _ = merchant_with_courier(client)
    create_order(client, admin, recipient_name="Ana Gómez", city="Cali", neighborhood="Granada")
    create_order(client, admin, recipient_name="Luis Mora", city="Palmira", neighborhood="Centro")
    third = create_order(client, admin, recipient_name="Ana Ruiz", neighborhood="El Peñón")
    client.patch(
        f"/api/v1/orders/{third['id']}/status", json={"status": "IN_TRANSIT"}, headers=admin
    )

    def search(query: str) -> tuple[str, list[str]]:
        res = client.get(f"/api/v1/orders?{query}", headers=admin)
        assert res.status_code == 200
        return res.headers["X-Total-Count"], [o["recipient_name"] for o in res.json()]

    assert search("q=ana")[0] == "2"
    assert search("q=PALMIRA") == ("1", ["Luis Mora"])
    assert search("q=peñón") == ("1", ["Ana Ruiz"])
    assert search(f"q={third['tracking_code'].lower()}") == ("1", ["Ana Ruiz"])
    assert search("q=ana&status=IN_TRANSIT") == ("1", ["Ana Ruiz"])
    assert search("q=%25") == ("0", [])  # LIKE wildcards are matched literally
    total, page = search("limit=2&offset=2")
    assert total == "3" and len(page) == 1
    listed = client.get("/api/v1/orders", headers=admin).json()
    assert all(o["events"] == [] for o in listed)  # listings skip the timeline


def test_cors_exposes_pagination_and_cache_headers() -> None:
    client = make_client()
    res = client.get(
        "/api/v1/orders",
        headers={"X-Tenant-ID": "moda-cali", "Origin": "http://localhost:5173"},
    )
    exposed = res.headers["access-control-expose-headers"].lower()
    assert "x-total-count" in exposed and "x-cache" in exposed


def _order(
    status: OrderStatus,
    created_at: datetime,
    *,
    city: str = "Cali",
    neighborhood: str = "",
    courier: str | None = None,
    delivered_after: timedelta | None = None,
) -> Order:
    order = Order(
        tenant_id=TENANT,
        recipient=Recipient(full_name="Cliente Demo", phone="3001234567"),
        address=Address(street="Calle 10 # 5-20", city=city, neighborhood=neighborhood),
        package_description="Caja",
        created_at=created_at,
        updated_at=created_at,
        status=status,
        assigned_courier_id=courier,
    )
    if delivered_after is not None:
        order.delivery_proof = DeliveryProof(
            method=DeliveryMethod.OTP,
            courier_id=courier or "courier",
            verified_at=created_at + delivered_after,
        )
    return order


def test_dashboard_stats_kpis_series_rankings_and_couriers() -> None:
    orders, users = InMemoryOrderRepository(), InMemoryUserRepository()
    for courier_id, name, active in (("c-1", "Carlos Ríos", True), ("c-2", "Ana Vera", False)):
        users.save(
            User(
                id=courier_id,
                tenant_id=TENANT,
                email=f"{courier_id}@moda.test",
                full_name=name,
                role=UserRole.COURIER,
                password_hash="scrypt$x",
                is_active=active,
            )
        )
    today_morning = NOW - timedelta(hours=5)  # 10:00 local
    yesterday = NOW - timedelta(days=1)
    for order in (
        _order(
            OrderStatus.DELIVERED,
            today_morning,
            neighborhood="Granada",
            courier="c-1",
            delivered_after=timedelta(minutes=30),
        ),
        _order(
            OrderStatus.DELIVERED,
            yesterday,
            neighborhood="granada ",
            courier="c-1",
            delivered_after=timedelta(minutes=90),
        ),
        _order(
            OrderStatus.DELIVERED,
            yesterday,
            neighborhood="Valle del Lili",
            courier="c-2",
            delivered_after=timedelta(minutes=60),
        ),
        _order(OrderStatus.CANCELLED, yesterday, city="palmira", neighborhood="Zamorano"),
        _order(OrderStatus.IN_TRANSIT, today_morning, neighborhood="Valle del Lili", courier="c-1"),
        _order(OrderStatus.CREATED, today_morning),
        _order(OrderStatus.CREATED, NOW - timedelta(days=20), city="Yumbo"),
    ):
        orders.save(order)
    orders.save(  # another tenant never leaks into the numbers
        Order(
            tenant_id=TenantId("otra-tienda"),
            recipient=Recipient(full_name="Ajeno", phone="3001234567"),
            address=Address(street="Calle 1 # 1-1", city="Cali", neighborhood="Granada"),
            package_description="Caja",
        )
    )

    stats = GetDashboardStatsUseCase(orders, users).execute(
        Actor(tenant_id="moda-cali", role=UserRole.ADMIN, user_id="admin"), now=NOW
    )

    assert stats.totals.all == 7
    assert (stats.totals.created, stats.totals.in_transit) == (2, 1)
    assert (stats.totals.delivered, stats.totals.cancelled) == (3, 1)
    assert (stats.today.created, stats.today.delivered) == (3, 1)
    assert stats.success_rate == 0.75
    assert stats.avg_delivery_minutes == 60.0
    assert stats.unassigned_open == 2
    assert len(stats.daily) == 14
    assert stats.daily[-1].date == "2026-12-04"
    assert (stats.daily[-1].created, stats.daily[-1].delivered) == (3, 1)
    assert (stats.daily[-2].created, stats.daily[-2].delivered) == (3, 2)
    assert [(c.city, c.count) for c in stats.top_cities] == [
        ("Cali", 5),
        ("Palmira", 1),
        ("Yumbo", 1),
    ]
    assert [(n.neighborhood, n.count) for n in stats.top_neighborhoods] == [
        ("Granada", 2),
        ("Valle del Lili", 2),
        ("Zamorano", 1),
    ]
    carlos, ana = stats.couriers
    assert (carlos.full_name, carlos.assigned_open, carlos.delivered_total) == ("Carlos Ríos", 1, 2)
    assert carlos.delivered_today == 1
    assert (ana.full_name, ana.is_active, ana.delivered_total) == ("Ana Vera", False, 1)


def test_dashboard_top_neighborhoods_keeps_six_and_breaks_ties_by_name() -> None:
    orders, users = InMemoryOrderRepository(), InMemoryUserRepository()
    for index, name in enumerate(
        ["Pance", "Capri", "Alameda", "Meléndez", "Juanambú", "Bretaña", "Siloé"]
    ):
        for _ in range(2 if index == 0 else 1):
            orders.save(_order(OrderStatus.CREATED, NOW, neighborhood=name))
    stats = GetDashboardStatsUseCase(orders, users).execute(
        Actor(tenant_id="moda-cali", role=UserRole.ADMIN), now=NOW
    )
    assert [n.neighborhood for n in stats.top_neighborhoods] == [
        "Pance",
        "Alameda",
        "Bretaña",
        "Capri",
        "Juanambú",
        "Meléndez",
    ]


def test_dashboard_without_closed_orders_and_role_rules() -> None:
    use_case = GetDashboardStatsUseCase(InMemoryOrderRepository(), InMemoryUserRepository())
    empty = use_case.execute(Actor(tenant_id="moda-cali", role=UserRole.ADMIN), now=NOW)
    assert empty.success_rate is None and empty.avg_delivery_minutes is None
    assert empty.top_neighborhoods == [] and empty.couriers == []
    with pytest.raises(PermissionDeniedError):
        use_case.execute(Actor(tenant_id="moda-cali", role=UserRole.COURIER, user_id="c"))


def test_dashboard_endpoint_shape_and_rbac() -> None:
    client = make_client()
    admin, courier, _ = merchant_with_courier(client)
    create_order(client, admin)
    res = client.get("/api/v1/dashboard/stats", headers=admin)
    assert res.status_code == 200
    body = res.json()
    assert set(body) >= {
        "generated_at",
        "totals",
        "today",
        "success_rate",
        "avg_delivery_minutes",
        "unassigned_open",
        "daily",
        "top_cities",
        "top_neighborhoods",
        "couriers",
    }
    assert body["top_neighborhoods"] == [{"neighborhood": "Valle del Lili", "count": 1}]
    assert body["couriers"][0]["full_name"] == "Carlos Ríos"
    assert client.get("/api/v1/dashboard/stats", headers=courier).status_code == 403


def test_waybill_includes_business_name() -> None:
    client = make_client()
    admin, _, _ = merchant_with_courier(client)
    order = create_order(client, admin)
    waybill = client.get(f"/api/v1/orders/{order['id']}/waybill", headers=admin).json()
    assert waybill["business_name"] == "Moda Cali"
    assert waybill["tracking_url"].endswith(f"/track/{order['tracking_code']}")


def test_public_tracking_ignores_corrupt_cache_payloads() -> None:
    repo, cache = InMemoryOrderRepository(), InMemoryCacheAdapter()
    order = _order(OrderStatus.CREATED, NOW, neighborhood="Granada")
    repo.save(order)
    code = str(order.tracking_code)
    cache.set(tracking_cache_key(code), '{"tracking_code": "legacy"}', 300)

    result = GetPublicTrackingUseCase(repo, cache).execute(code)
    assert result.cache_hit is False
    assert result.snapshot.business_name == "moda-cali"  # no tenant repository wired
    assert GetPublicTrackingUseCase(repo, cache).execute(code).cache_hit is True


def test_legacy_header_mode_still_works_for_integrations() -> None:
    client = make_client()
    headers = {"X-Tenant-ID": "tienda-k6"}
    order = create_order(client, headers)
    assert order["events"][0]["actor"] == "Integración API"
    stats = client.get("/api/v1/dashboard/stats", headers=headers)
    assert stats.status_code == 200 and stats.json()["totals"]["all"] == 1
    token_headers = bearer("not-a-jwt")
    assert client.get("/api/v1/orders", headers=token_headers).status_code == 401
