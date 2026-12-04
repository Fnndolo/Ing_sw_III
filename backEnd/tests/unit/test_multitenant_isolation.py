"""Tests proving strict multitenant isolation across repository adapters (US-07)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.adapters.persistence.in_memory_order_repository import InMemoryOrderRepository
from app.adapters.persistence.oracle_order_repository import SQLAlchemyOrderRepository
from app.config import Settings
from app.domain.entities.order import OrderStatus
from app.main import create_app
from app.ports.output.order_repository import OrderRepositoryPort


def _build_sqlalchemy_repo() -> SQLAlchemyOrderRepository:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    repo = SQLAlchemyOrderRepository(engine)
    repo.create_tables()
    return repo


@pytest.mark.parametrize("repo_factory", [InMemoryOrderRepository, _build_sqlalchemy_repo])
def test_tenants_cannot_read_list_update_or_print_other_tenants_orders(
    repo_factory: type[OrderRepositoryPort],
) -> None:
    repo = repo_factory()
    client = TestClient(create_app(settings=Settings(app_env="test"), order_repository=repo))

    payload = {
        "recipient_name": "Laura Martínez",
        "recipient_phone": "3201112233",
        "street": "Carrera 66 # 10-50",
        "city": "Cali",
        "neighborhood": "Limonar",
        "package_description": "Bolso de cuero",
        "weight_kg": 0.9,
    }

    order_a = client.post(
        "/api/v1/orders", json=payload, headers={"X-Tenant-ID": "tenant-alfa"}
    ).json()
    order_b = client.post(
        "/api/v1/orders", json=payload, headers={"X-Tenant-ID": "tenant-beta"}
    ).json()

    # Tenant A sees only Order A
    list_a = client.get("/api/v1/orders", headers={"X-Tenant-ID": "tenant-alfa"}).json()
    assert [o["id"] for o in list_a] == [order_a["id"]]

    # Tenant A cannot GET, PATCH, or fetch QR waybill for Order B
    assert (
        client.get(f"/api/v1/orders/{order_b['id']}", headers={"X-Tenant-ID": "tenant-alfa"})
        .status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/orders/{order_b['id']}/status",
            json={"status": OrderStatus.IN_TRANSIT.value},
            headers={"X-Tenant-ID": "tenant-alfa"},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/orders/{order_b['id']}/waybill",
            headers={"X-Tenant-ID": "tenant-alfa"},
        ).status_code
        == 404
    )

    # Tenant B can transition its own order cleanly
    ok_patch = client.patch(
        f"/api/v1/orders/{order_b['id']}/status",
        json={"status": OrderStatus.IN_TRANSIT.value},
        headers={"X-Tenant-ID": "tenant-beta"},
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["status"] == "IN_TRANSIT"
