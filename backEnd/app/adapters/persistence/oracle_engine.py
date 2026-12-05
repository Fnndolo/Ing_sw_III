"""SQLAlchemy engine factory for Oracle Database 21c XE (python-oracledb Thin mode)."""

from contextlib import suppress
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import URL

CLEAR_SESSION_CONTEXT_SQL = "BEGIN dropflow.dropflow_tenant_ctx.clear_context; END;"
SET_UTC_SESSION_SQL = "ALTER SESSION SET TIME_ZONE = '+00:00'"


def build_oracle_url(
    host: str,
    port: int,
    service_name: str,
    user: str,
    password: str,
) -> URL:
    """Build an ``oracle+oracledb`` URL; URL.create escapes special characters in passwords."""
    return URL.create(
        drivername="oracle+oracledb",
        username=user,
        password=password,
        host=host,
        port=port,
        query={"service_name": service_name},
    )


def clear_session_context(dbapi_connection: Any, _connection_record: Any = None) -> None:
    """Pool ``checkin`` hook: drop tenant/tracking VPD context before reusing a connection.

    Repository methods always set the context they need, so this is defense in depth:
    a pooled Oracle session must never carry another tenant's SYS_CONTEXT around.
    """
    if dbapi_connection is None:
        return
    # A broken connection is discarded by the pool anyway; never fail the checkin.
    with suppress(Exception):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(CLEAR_SESSION_CONTEXT_SQL)
        finally:
            cursor.close()


def set_utc_session(dbapi_connection: Any, _connection_record: Any = None) -> None:
    """Pool ``connect`` hook: interpret bound timestamps as UTC.

    python-oracledb does not send a datetime's tzinfo; Oracle converts the bound value to
    TIMESTAMP WITH TIME ZONE with SESSIONTIMEZONE, which follows the client machine. The
    domain always works in UTC, so the session must too (e.g. an API run outside Docker
    with Colombian local time would otherwise shift every timestamp by five hours).
    """
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute(SET_UTC_SESSION_SQL)
    finally:
        cursor.close()


def create_oracle_engine(url: URL, pool_size: int = 10, max_overflow: int = 20) -> Engine:
    """Create a pooled engine; connections are opened lazily on first use."""
    engine = create_engine(
        url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_pre_ping=True,
    )
    event.listen(engine, "connect", set_utc_session)
    event.listen(engine, "checkin", clear_session_context)
    return engine
