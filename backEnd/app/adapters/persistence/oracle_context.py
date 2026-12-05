"""Helpers that bind the Oracle VPD application context (DROPFLOW_CTX) to a session.

Each helper is a no-op on other dialects (SQLite in tests). The three modes are mutually
exclusive inside the PL/SQL package: setting one clears the others.
"""

from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

_SET_TENANT_SQL = text("BEGIN dropflow.dropflow_tenant_ctx.set_tenant(:tenant_id); END;")
_SET_PUBLIC_TRACKING_SQL = text(
    "BEGIN dropflow.dropflow_tenant_ctx.set_public_tracking(:tracking_code); END;"
)
_SET_LOGIN_EMAIL_SQL = text("BEGIN dropflow.dropflow_tenant_ctx.set_login_email(:email); END;")

# ORA-02291: integrity constraint violated - parent key not found (e.g. fk_orders_tenant).
ORACLE_PARENT_KEY_NOT_FOUND = "ORA-02291"


def _is_oracle(engine: Engine) -> bool:
    return engine.dialect.name == "oracle"


def apply_tenant_context(session: Session, engine: Engine, tenant_id: str) -> None:
    """Authenticated tenant scope: SELECT and DML limited to tenant_id."""
    if _is_oracle(engine):
        session.execute(_SET_TENANT_SQL, {"tenant_id": tenant_id})


def apply_public_tracking_context(session: Session, engine: Engine, tracking_code: str) -> None:
    """Unauthenticated tracking: read-only access to one order and its events."""
    if _is_oracle(engine):
        session.execute(_SET_PUBLIC_TRACKING_SQL, {"tracking_code": tracking_code})


def apply_login_context(session: Session, engine: Engine, email: str) -> None:
    """Login / uniqueness check: read-only access to the user row with that e-mail."""
    if _is_oracle(engine):
        session.execute(_SET_LOGIN_EMAIL_SQL, {"email": email})
