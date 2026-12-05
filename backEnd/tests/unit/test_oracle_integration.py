"""Tests for the Oracle 21c XE wiring (US-07): backend switch, engine factory and mapping.

They run without an Oracle container (SQLite + test doubles) so CI stays fast; the live
VPD/RLS behaviour is validated against the Docker stack (see docs/oracle-integration.md).
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import TIMESTAMP, DateTime, create_engine, event, text
from sqlalchemy.dialects import oracle
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

import app.main as main_module
from app.adapters.persistence.in_memory_order_repository import InMemoryOrderRepository
from app.adapters.persistence.oracle_engine import (
    CLEAR_SESSION_CONTEXT_SQL,
    SET_UTC_SESSION_SQL,
    build_oracle_url,
    clear_session_context,
    create_oracle_engine,
    set_utc_session,
)
from app.adapters.persistence.oracle_order_repository import (
    SQLAlchemyOrderRepository,
    is_unknown_tenant_violation,
)
from app.adapters.persistence.sqlalchemy_models import Base, OrderEventRecord, OrderRecord
from app.config import Settings
from app.domain.entities.order import Address, Order, OrderEventType, OrderStatus, Recipient
from app.domain.exceptions import UnknownTenantError
from app.domain.value_objects.tenant_id import TenantId
from app.main import build_order_repository, create_app

ORDER_PAYLOAD = {
    "recipient_name": "Ana Gómez",
    "recipient_phone": "3001234567",
    "street": "Calle 5 # 38-20",
    "city": "Cali",
    "package_description": "Caja con zapatos",
    "weight_kg": 1.2,
}

FK_VIOLATION = (
    "ORA-02291: integrity constraint (DROPFLOW.FK_ORDERS_TENANT) violated - parent key not found"
)


def _sqlite_engine() -> Engine:
    return create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


def _sqlite_repo_rejecting_tenant(tenant_id: str) -> SQLAlchemyOrderRepository:
    """SQLite repo whose trigger mimics Oracle's fk_orders_tenant error for one tenant."""
    engine = _sqlite_engine()
    repo = SQLAlchemyOrderRepository(engine)
    repo.create_tables()
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TRIGGER fk_orders_tenant BEFORE INSERT ON orders "
                f"WHEN NEW.tenant_id = '{tenant_id}' "
                f"BEGIN SELECT RAISE(ABORT, '{FK_VIOLATION}'); END;"
            )
        )
    return repo


def _new_order(tenant_id: str) -> Order:
    return Order(
        tenant_id=TenantId(tenant_id),
        recipient=Recipient(full_name="Ana Gómez", phone="3001234567"),
        address=Address(street="Calle 5 # 38-20", city="Cali"),
        package_description="Caja con zapatos",
    )


def test_memory_backend_is_the_default_and_builds_in_memory_repository() -> None:
    assert Settings.model_fields["storage_backend"].default == "memory"
    repo = build_order_repository(Settings(app_env="test", storage_backend="memory"))
    assert isinstance(repo, InMemoryOrderRepository)


def test_build_oracle_url_targets_xepdb1_in_thin_mode_and_escapes_password() -> None:
    url = build_oracle_url(
        host="oracle-xe",
        port=1521,
        service_name="XEPDB1",
        user="dropflow",
        password="p@ss:w/rd!",
    )
    assert url.drivername == "oracle+oracledb"
    assert (url.host, url.port, url.username) == ("oracle-xe", 1521, "dropflow")
    assert url.query["service_name"] == "XEPDB1"
    round_trip = make_url(url.render_as_string(hide_password=False))
    assert round_trip.password == "p@ss:w/rd!"
    assert round_trip.host == "oracle-xe"


def test_oracle_backend_wires_sqlalchemy_repository_through_the_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sqlite_engine = _sqlite_engine()
    captured: dict[str, object] = {}

    def fake_create_oracle_engine(url: object, pool_size: int, max_overflow: int) -> Engine:
        captured.update(url=url, pool_size=pool_size, max_overflow=max_overflow)
        return sqlite_engine

    monkeypatch.setattr(main_module, "create_oracle_engine", fake_create_oracle_engine)
    cfg = Settings(
        app_env="test",
        storage_backend="oracle",
        oracle_host="db.internal",
        oracle_user="dropflow",
        oracle_password="secret",
        oracle_pool_size=5,
        oracle_max_overflow=7,
    )

    repo = build_order_repository(cfg)
    assert isinstance(repo, SQLAlchemyOrderRepository)
    repo.create_tables()
    assert captured["pool_size"] == 5
    assert captured["max_overflow"] == 7
    assert captured["url"].host == "db.internal"  # type: ignore[attr-defined]

    client = TestClient(create_app(settings=cfg))
    created = client.post(
        "/api/v1/orders", json=ORDER_PAYLOAD, headers={"X-Tenant-ID": "tienda-cali-01"}
    )
    assert created.status_code == 201
    listed = client.get("/api/v1/orders", headers={"X-Tenant-ID": "tienda-cali-01"}).json()
    assert [o["id"] for o in listed] == [created.json()["id"]]

    tracking = client.get(f"/api/v1/public/track/{created.json()['tracking_code']}")
    assert tracking.status_code == 200
    assert tracking.json()["neighborhood"] == ""


def test_oracle_null_text_columns_are_mapped_back_to_empty_strings() -> None:
    now = datetime.now(UTC)
    record = OrderRecord(
        id="7d2f3c1e-0000-4000-8000-000000000001",
        tenant_id="tienda-cali-01",
        tracking_code="DF-ABCDEFGH",
        status="CREATED",
        recipient_name="Ana Gómez",
        recipient_phone="3001234567",
        recipient_email=None,
        street="Calle 5 # 38-20",
        city="Cali",
        neighborhood=None,  # Oracle stores '' as NULL
        reference=None,
        package_description="Caja con zapatos",
        weight_kg=1.0,
        created_at=now,
        updated_at=now,
    )
    order = SQLAlchemyOrderRepository._to_domain(record)
    assert order.address.neighborhood == ""
    assert order.address.reference == ""


def test_unknown_tenant_violation_is_detected_only_for_the_tenant_foreign_key() -> None:
    fk_error = IntegrityError("INSERT INTO orders", {}, Exception(FK_VIOLATION))
    duplicate = IntegrityError(
        "INSERT INTO orders",
        {},
        Exception("ORA-00001: unique constraint (DROPFLOW.UQ_ORDERS_TRACKING_CODE) violated"),
    )
    assert is_unknown_tenant_violation(fk_error)
    assert not is_unknown_tenant_violation(duplicate)


def test_saving_order_for_unregistered_tenant_raises_domain_error_and_rolls_back() -> None:
    repo = _sqlite_repo_rejecting_tenant("ghost-tenant")

    with pytest.raises(UnknownTenantError, match="ghost-tenant"):
        repo.save(_new_order("ghost-tenant"))

    # The failed transaction was rolled back: the repository keeps working.
    saved = repo.save(_new_order("tienda-cali-01"))
    assert repo.get_by_id(TenantId("tienda-cali-01"), saved.id) is not None


def test_other_integrity_errors_are_not_masked_as_unknown_tenant() -> None:
    repo = _sqlite_repo_rejecting_tenant("ghost-tenant")
    order = _new_order("tienda-cali-01")
    repo.save(order)

    with pytest.raises(IntegrityError):
        repo.save(order)  # duplicate primary key


def test_api_returns_403_when_tenant_is_not_registered() -> None:
    repo = _sqlite_repo_rejecting_tenant("ghost-tenant")
    client = TestClient(create_app(settings=Settings(app_env="test"), order_repository=repo))

    response = client.post(
        "/api/v1/orders", json=ORDER_PAYLOAD, headers={"X-Tenant-ID": "ghost-tenant"}
    )
    assert response.status_code == 403
    assert "not registered" in response.json()["detail"]


class _FakeCursor:
    def __init__(self, fail: bool = False) -> None:
        self.executed: list[str] = []
        self.closed = False
        self._fail = fail

    def execute(self, sql: str) -> None:
        if self._fail:
            raise RuntimeError("ORA-03113: end-of-file on communication channel")
        self.executed.append(sql)

    def close(self) -> None:
        self.closed = True


class _FakeConnection:
    def __init__(self, cursor: _FakeCursor) -> None:
        self._cursor = cursor

    def cursor(self) -> _FakeCursor:
        return self._cursor


def test_checkin_hook_clears_vpd_context_before_connection_reuse() -> None:
    cursor = _FakeCursor()
    clear_session_context(_FakeConnection(cursor), None)
    assert cursor.executed == [CLEAR_SESSION_CONTEXT_SQL]
    assert cursor.closed


def test_checkin_hook_never_breaks_the_pool() -> None:
    cursor = _FakeCursor(fail=True)
    clear_session_context(_FakeConnection(cursor), None)
    assert cursor.closed
    clear_session_context(None, None)


def test_create_oracle_engine_uses_thin_driver_pool_and_checkin_hook() -> None:
    pytest.importorskip("oracledb")
    engine = create_oracle_engine(
        build_oracle_url("oracle-xe", 1521, "XEPDB1", "dropflow", "secret"),
        pool_size=3,
        max_overflow=4,
    )
    try:
        assert engine.dialect.name == "oracle"
        assert engine.dialect.driver == "oracledb"
        assert engine.pool.size() == 3  # type: ignore[attr-defined]
        assert event.contains(engine, "checkin", clear_session_context)
        assert event.contains(engine, "connect", set_utc_session)
    finally:
        engine.dispose()


def test_connect_hook_pins_the_oracle_session_to_utc() -> None:
    cursor = _FakeCursor()
    set_utc_session(_FakeConnection(cursor), None)
    assert cursor.executed == [SET_UTC_SESSION_SQL]
    assert cursor.closed


def test_timestamps_bind_as_oracle_timestamp_never_as_date() -> None:
    """Oracle DATE drops fractional seconds; every datetime column must map to TIMESTAMP."""
    dialect = oracle.dialect()
    datetime_columns = [
        column
        for table in Base.metadata.tables.values()
        for column in table.columns
        if isinstance(column.type, DateTime)
    ]
    assert datetime_columns
    for column in datetime_columns:
        assert isinstance(column.type, TIMESTAMP), column
        assert not isinstance(column.type.dialect_impl(dialect), oracle.DATE), column


def test_timeline_keeps_microseconds_and_breaks_same_instant_ties_by_lifecycle() -> None:
    repo = SQLAlchemyOrderRepository(_sqlite_engine())
    repo.create_tables()
    order = repo.save(_new_order("tienda-cali-01"))
    order.assign_courier("courier-1", "Carlos Ríos")
    order.transition_to(OrderStatus.IN_TRANSIT)
    stored = repo.update(order)
    times = [event.occurred_at for event in stored.events]
    assert times == sorted(times) and len(set(times)) == len(times)

    # Legacy rows truncated to whole seconds: ids sort opposite to the lifecycle.
    instant = datetime(2026, 12, 4, 15, 0, tzinfo=UTC)
    with repo._session_factory() as session:
        session.query(OrderEventRecord).delete()
        for event_id, event_type in (
            ("a-in-transit", OrderEventType.IN_TRANSIT),
            ("b-assigned", OrderEventType.ASSIGNED),
            ("c-created", OrderEventType.CREATED),
        ):
            session.add(
                OrderEventRecord(
                    id=event_id,
                    order_id=order.id,
                    tenant_id="tienda-cali-01",
                    event_type=event_type.value,
                    occurred_at=instant,
                )
            )
        session.add(
            OrderEventRecord(
                id="0-delivered",
                order_id=order.id,
                tenant_id="tienda-cali-01",
                event_type=OrderEventType.DELIVERED.value,
                occurred_at=instant + timedelta(seconds=1),
            )
        )
        session.commit()

    reloaded = repo.get_by_id(TenantId("tienda-cali-01"), order.id)
    assert reloaded is not None
    assert [event.event_type for event in reloaded.events] == [
        OrderEventType.CREATED,
        OrderEventType.ASSIGNED,
        OrderEventType.IN_TRANSIT,
        OrderEventType.DELIVERED,
    ]
