"""SQLAlchemy ORM models for Oracle 21c XE multitenant persistence.

On Oracle the tables are created by baseDatos/migrations (VPD policies included);
`Base.metadata.create_all` is only used for SQLite in tests and quick local bootstraps.

Timestamps are mapped as TIMESTAMP, never the generic DateTime: on Oracle SQLAlchemy binds
DateTime as DATE, which silently drops the fractional seconds (and the timeline order of
events recorded within the same second).
"""

from datetime import UTC, datetime

from sqlalchemy import TIMESTAMP, Boolean, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base for DropFlow relational tables."""


class TenantRecord(Base):
    """Registered merchant (no VPD: tenant metadata is not tenant-private data)."""

    __tablename__ = "tenants"

    tenant_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    business_name: Mapped[str] = mapped_column(String(150), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=_utcnow
    )


class UserRecord(Base):
    """Merchant administrator or courier account (VPD: tenant, or login e-mail lookup)."""

    __tablename__ = "users"
    __table_args__ = (Index("idx_users_tenant_role", "tenant_id", "role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=_utcnow
    )


class OrderRecord(Base):
    """Relational representation of a tenant-scoped delivery order."""

    __tablename__ = "orders"
    __table_args__ = (
        Index("idx_orders_tenant_tracking", "tenant_id", "tracking_code"),
        Index("idx_orders_tenant_created_at", "tenant_id", "created_at"),
        Index("idx_orders_tenant_status", "tenant_id", "status"),
        Index("idx_orders_tenant_courier", "tenant_id", "assigned_courier_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(50), nullable=False)
    tracking_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="CREATED")
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    recipient_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    recipient_email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    street: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    neighborhood: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    reference: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    package_description: Mapped[str] = mapped_column(String(250), nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=_utcnow
    )
    otp_code: Mapped[str | None] = mapped_column(String(4), nullable=True)
    otp_expires_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    delivery_method: Mapped[str | None] = mapped_column(String(20), nullable=True)
    courier_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    signature_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    assigned_courier_id: Mapped[str | None] = mapped_column(String(36), nullable=True)


class OrderEventRecord(Base):
    """Append-only audit trail of an order (VPD: tenant, or the public tracking code)."""

    __tablename__ = "order_events"
    __table_args__ = (Index("idx_order_events_order", "order_id", "occurred_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    tenant_id: Mapped[str] = mapped_column(String(50), nullable=False)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    detail: Mapped[str | None] = mapped_column(String(300), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=_utcnow
    )
