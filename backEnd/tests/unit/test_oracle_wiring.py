"""Unit tests for Oracle 21c XE wiring, Thin-mode URL builder, FK enforcement, and VPD hooks."""

from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

from app.adapters.persistence.oracle_order_repository import SQLAlchemyOrderRepository
from app.config import Settings
from app.domain.entities.order import Address, Order, Recipient
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode
from app.main import _resolve_order_repository


def test_oracle_sqlalchemy_url_encodes_special_password_characters() -> None:
    settings = Settings(
        oracle_host="oracle-xe",
        oracle_port=1521,
        oracle_service_name="XEPDB1",
        oracle_user="dropflow",
        oracle_password="P@ss/word!2026",
    )
    assert settings.oracle_sqlalchemy_url == (
        "oracle+oracledb://dropflow:P%40ss%2Fword%212026@oracle-xe:1521/?service_name=XEPDB1"
    )


def test_resolve_order_repository_wires_oracle_backend_when_configured() -> None:
    fake_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    cfg = Settings(
        storage_backend="oracle",
        oracle_host="oracle-xe",
        oracle_user="dropflow",
        oracle_password="secret",
        oracle_pool_size=12,
        oracle_max_overflow=24,
    )

    with patch(
        "app.main.build_oracle_engine",
        return_value=fake_engine,
    ) as mock_build:
        repo = _resolve_order_repository(cfg)

    assert isinstance(repo, SQLAlchemyOrderRepository)
    mock_build.assert_called_once_with(
        sqlalchemy_url=cfg.oracle_sqlalchemy_url,
        pool_size=12,
        max_overflow=24,
    )


def test_sqlalchemy_repository_satisfies_tenant_foreign_key_constraint() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    repo = SQLAlchemyOrderRepository(engine)
    repo.create_tables()

    order = Order(
        tenant_id=TenantId("pyme-fk-test"),
        recipient=Recipient(full_name="Diana Ortiz", phone="3167778899"),
        address=Address(street="Calle 44 # 12-08", city="Cali"),
        package_description="Caja de cosméticos",
    )
    saved = repo.save(order)
    found = repo.get_by_tracking_code(saved.tracking_code)

    assert found is not None
    assert found.id == saved.id
    assert str(found.tenant_id) == "pyme-fk-test"


def test_oracle_vpd_context_hooks_execute_plsql_procedures_on_oracle_dialect() -> None:
    fake_engine = MagicMock()
    fake_engine.dialect.name = "oracle"
    repo = SQLAlchemyOrderRepository(fake_engine)
    fake_session = MagicMock()

    repo._apply_tenant_context(fake_session, TenantId("tienda-cali-01"))
    repo._apply_public_tracking_context(fake_session, TrackingCode("DF-ABCD1234"))
    repo._clear_oracle_context(fake_session)

    executed_sql = [str(call.args[0]) for call in fake_session.execute.call_args_list]
    assert any("set_tenant" in sql for sql in executed_sql)
    assert any("set_public_tracking" in sql for sql in executed_sql)
    assert any("clear_context" in sql for sql in executed_sql)
