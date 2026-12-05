"""SQLAlchemy adapters (users, tenants, events, search, stats) on SQLite, plus a full API run."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

from app.adapters.persistence.oracle_order_repository import SQLAlchemyOrderRepository
from app.adapters.persistence.sqlalchemy_models import Base
from app.adapters.persistence.sqlalchemy_user_repository import (
    SQLAlchemyTenantRepository,
    SQLAlchemyUserRepository,
)
from app.domain.entities.auth import UserRole
from app.domain.entities.order import (
    Address,
    Order,
    OrderEventType,
    OrderStatus,
    Recipient,
)
from app.domain.entities.tenant import Tenant
from app.domain.entities.user import User
from app.domain.exceptions import (
    EmailAlreadyRegisteredError,
    TenantAlreadyExistsError,
    UnknownTenantError,
)
from app.domain.value_objects.tenant_id import TenantId
from tests.unit.support import bearer, create_courier, create_order, login, make_client, register

TENANT = TenantId("moda-cali")


def _engine() -> Engine:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine


def _user(email: str, role: UserRole = UserRole.COURIER, name: str = "Carlos Ríos") -> User:
    return User(
        tenant_id=TENANT,
        email=email,
        full_name=name,
        role=role,
        password_hash="scrypt$16384$8$1$c2FsdA==$aGFzaA==",
        phone="3157781234",
    )


def test_user_and_tenant_repositories_round_trip_and_uniqueness() -> None:
    engine = _engine()
    tenants, users = SQLAlchemyTenantRepository(engine), SQLAlchemyUserRepository(engine)

    tenants.save(Tenant(tenant_id=TENANT, business_name="Moda Cali", contact_email="a@b.co"))
    with pytest.raises(TenantAlreadyExistsError):
        tenants.save(Tenant(tenant_id=TENANT, business_name="Copia", contact_email="c@d.co"))
    assert tenants.get(TENANT).business_name == "Moda Cali"  # type: ignore[union-attr]
    assert tenants.get(TenantId("no-existe")) is None

    carlos = users.save(_user("carlos@moda.test"))
    users.save(_user("ana@moda.test", UserRole.ADMIN, "Ana Gómez"))
    with pytest.raises(EmailAlreadyRegisteredError):
        users.save(_user("CARLOS@moda.test"))

    assert users.get_by_email(" Carlos@Moda.test ").id == carlos.id  # type: ignore[union-attr]
    assert users.get_by_email("not an email") is None
    assert users.get_by_id(TenantId("otra-tienda"), carlos.id) is None
    assert [u.full_name for u in users.list_by_tenant(TENANT)] == ["Ana Gómez", "Carlos Ríos"]
    assert [u.email for u in users.list_by_tenant(TENANT, UserRole.COURIER)] == ["carlos@moda.test"]

    carlos.update_profile(full_name="Carlos A. Ríos", phone="")
    carlos.set_active(False)
    updated = users.update(carlos)
    assert (updated.full_name, updated.phone, updated.is_active) == ("Carlos A. Ríos", None, False)
    ghost = _user("ghost@moda.test")
    with pytest.raises(KeyError):
        users.update(ghost)


def test_user_for_unregistered_tenant_maps_oracle_fk_error() -> None:
    engine = _engine()
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TRIGGER fk_users_tenant BEFORE INSERT ON users "
                "BEGIN SELECT RAISE(ABORT, 'ORA-02291: integrity constraint "
                "(DROPFLOW.FK_USERS_TENANT) violated - parent key not found'); END;"
            )
        )
    with pytest.raises(UnknownTenantError):
        SQLAlchemyUserRepository(engine).save(_user("carlos@moda.test"))


def _order(created_at: datetime, **address: str) -> Order:
    return Order(
        tenant_id=TENANT,
        recipient=Recipient(full_name="Valentina Ospina", phone="3165550011"),
        address=Address(street="Carrera 100 # 16-20", city="Cali", **address),
        package_description="Zapatillas",
        created_at=created_at,
        updated_at=created_at,
    )


def test_order_events_assignment_search_count_and_stats_rows() -> None:
    repo = SQLAlchemyOrderRepository(_engine())
    now = datetime.now(UTC)
    order = _order(now - timedelta(hours=2), neighborhood="Valle del Lili")
    order.record_event(OrderEventType.CREATED, "Paula", occurred_at=order.created_at)
    saved = repo.save(order)
    assert [e.event_type for e in saved.events] == [OrderEventType.CREATED]

    saved.assign_courier("courier-1", "Carlos Ríos", actor="Paula")
    saved.transition_to(OrderStatus.IN_TRANSIT, actor="Carlos Ríos")
    updated = repo.update(saved)
    assert [e.event_type for e in updated.events] == [
        OrderEventType.CREATED,
        OrderEventType.ASSIGNED,
        OrderEventType.IN_TRANSIT,
    ]
    assert updated.events[1].detail == "Carlos Ríos"
    assert repo.update(updated).events == updated.events  # nothing duplicated

    loaded = repo.get_by_tracking_code(updated.tracking_code)
    assert loaded is not None and loaded.assigned_courier_id == "courier-1"
    assert len(loaded.events) == 3

    repo.save(_order(now, neighborhood="Granada"))
    assert repo.count_by_tenant(TENANT) == 2
    assert repo.count_by_tenant(TENANT, search="LILI") == 1
    assert repo.count_by_tenant(TENANT, courier_id="courier-1") == 1
    assert repo.count_by_tenant(TENANT, status=OrderStatus.IN_TRANSIT, search="granada") == 0
    assert repo.count_by_tenant(TENANT, search="100%") == 0
    page = repo.list_by_tenant(TENANT, search="valentina", limit=1)
    assert len(page) == 1 and page[0].events == []

    rows = repo.stats_rows(TENANT)
    assert {r.neighborhood for r in rows} == {"Valle del Lili", "Granada"}
    assert {r.assigned_courier_id for r in rows} == {"courier-1", None}


def test_full_flow_on_sqlalchemy_adapters() -> None:
    engine = _engine()
    client = make_client(
        order_repository=SQLAlchemyOrderRepository(engine),
        user_repository=SQLAlchemyUserRepository(engine),
        tenant_repository=SQLAlchemyTenantRepository(engine),
    )
    admin = bearer(register(client)["access_token"])
    courier_id = create_courier(client, admin, "carlos@modacali.test")["id"]
    courier = login(client, "carlos@modacali.test")

    order = create_order(client, admin)
    client.post(
        f"/api/v1/orders/{order['id']}/assign", json={"courier_id": courier_id}, headers=admin
    )
    client.patch(
        f"/api/v1/orders/{order['id']}/status", json={"status": "IN_TRANSIT"}, headers=courier
    )
    delivered = client.post(
        f"/api/v1/orders/{order['id']}/deliver",
        json={"signature_data": "data:image/png;base64," + "A" * 40},
        headers=courier,
    ).json()
    assert delivered["status"] == "DELIVERED"
    assert delivered["delivery_proof"]["courier_name"] == "Carlos Ríos"

    tracking = client.get(f"/api/v1/public/track/{order['tracking_code']}").json()
    assert tracking["business_name"] == "Moda Cali"
    assert [e["event_type"] for e in tracking["events"]] == [
        "CREATED",
        "ASSIGNED",
        "IN_TRANSIT",
        "DELIVERED",
    ]
    stats = client.get("/api/v1/dashboard/stats", headers=admin).json()
    assert stats["totals"]["delivered"] == 1
    assert stats["couriers"][0]["delivered_today"] == 1
