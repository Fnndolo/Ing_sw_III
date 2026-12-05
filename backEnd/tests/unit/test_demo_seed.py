"""Demo dataset: deterministic, coherent, idempotent and never loaded in tests."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.adapters.demo.demo_seed import (
    ANDRES,
    DEMO_PASSWORD,
    DEMO_USERS,
    build_demo_orders,
    seed_demo_dataset,
)
from app.adapters.persistence.in_memory_order_repository import InMemoryOrderRepository
from app.adapters.persistence.in_memory_user_repository import (
    InMemoryTenantRepository,
    InMemoryUserRepository,
)
from app.config import Settings
from app.domain.entities.order import OrderEventType, OrderStatus
from app.domain.value_objects.tenant_id import TenantId
from app.main import create_app
from scripts import seed_demo
from tests.unit.support import FAST_HASHER

NOW = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)


def test_demo_orders_are_deterministic_and_chronologically_coherent() -> None:
    first, again = build_demo_orders(NOW), build_demo_orders(datetime(2027, 1, 9, tzinfo=UTC))
    assert first[0].tracking_code == again[0].tracking_code  # idempotence marker
    assert len({o.tracking_code for o in first}) == len(first) >= 80

    statuses = {o.status for o in first}
    assert statuses == set(OrderStatus)
    for order in first:
        times = [e.occurred_at for e in order.events]
        assert times == sorted(times) and times[-1] <= NOW
        assert order.events[0].event_type == OrderEventType.CREATED
        if order.status == OrderStatus.DELIVERED:
            assert order.delivery_proof is not None and order.assigned_courier_id
        if order.assigned_courier_id == ANDRES.id:
            assert order.status in (OrderStatus.DELIVERED, OrderStatus.CANCELLED)
    assert sum(1 for o in first if o.is_open and o.assigned_courier_id is None) == 2


def test_seed_is_idempotent() -> None:
    tenants, users, orders = (
        InMemoryTenantRepository(),
        InMemoryUserRepository(),
        InMemoryOrderRepository(),
    )
    inserted = seed_demo_dataset(tenants, users, orders, FAST_HASHER, NOW)
    assert inserted > 0
    assert seed_demo_dataset(tenants, users, orders, FAST_HASHER, NOW) == 0
    assert len(users.list_by_tenant(TenantId(DEMO_USERS[0].tenant_id))) == 4


def test_development_memory_backend_starts_with_demo_accounts_but_tests_do_not() -> None:
    dev = TestClient(
        create_app(settings=Settings(app_env="development"), password_hasher=FAST_HASHER)
    )
    res = dev.post(
        "/api/v1/auth/login", json={"email": "admin@tiendacali.test", "password": DEMO_PASSWORD}
    )
    assert res.status_code == 200
    assert res.json()["user"]["business_name"] == "Tienda Cali Centro"

    test_app = TestClient(create_app(settings=Settings(app_env="test")))
    res = test_app.post(
        "/api/v1/auth/login", json={"email": "admin@tiendacali.test", "password": DEMO_PASSWORD}
    )
    assert res.status_code == 401


def test_seed_script_never_blocks_the_api_unless_strict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(seed_demo, "Settings", lambda: Settings(app_env="test"))
    assert seed_demo.main([]) == 0

    def boom(_settings: Settings) -> int:
        raise RuntimeError("ORA-12541: no listener")

    monkeypatch.setattr(seed_demo, "run", boom)
    assert seed_demo.main([]) == 0
    assert seed_demo.main(["--strict"]) == 1
