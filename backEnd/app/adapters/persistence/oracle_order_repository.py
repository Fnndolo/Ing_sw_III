"""SQLAlchemy multitenant repository adapter for Oracle 21c XE (and SQLite in tests)."""

from datetime import UTC, datetime

from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.persistence.sqlalchemy_models import Base, OrderRecord, TenantRecord
from app.domain.entities.order import (
    Address,
    DeliveryMethod,
    DeliveryProof,
    Order,
    OrderStatus,
    Recipient,
)
from app.domain.value_objects.otp_code import OTPCode
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def build_oracle_engine(
    sqlalchemy_url: str,
    pool_size: int = 10,
    max_overflow: int = 20,
) -> Engine:
    """Create a pooled SQLAlchemy engine targeting Oracle 21c XE (oracledb Thin mode)."""
    return create_engine(
        sqlalchemy_url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_pre_ping=True,
    )


class SQLAlchemyOrderRepository:
    """OrderRepositoryPort backed by SQLAlchemy with Oracle VPD/RLS tenant binding."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def create_tables(self) -> None:
        """Create ORM tables (used for local SQLite tests and quick dev bootstrap)."""
        Base.metadata.create_all(self._engine)

    def _apply_tenant_context(self, session: Session, tenant_id: TenantId) -> None:
        """Bind Oracle SYS_CONTEXT for Row-Level Security when connected to Oracle."""
        if self._engine.dialect.name == "oracle":
            session.execute(
                text("BEGIN dropflow.dropflow_tenant_ctx.set_tenant(:tenant_id); END;"),
                {"tenant_id": str(tenant_id)},
            )

    def _apply_public_tracking_context(
        self,
        session: Session,
        tracking_code: TrackingCode,
    ) -> None:
        """Bind single-row public tracking SYS_CONTEXT for unauthenticated Oracle lookups."""
        if self._engine.dialect.name == "oracle":
            session.execute(
                text(
                    "BEGIN dropflow.dropflow_tenant_ctx.set_public_tracking(:tracking_code); END;"
                ),
                {"tracking_code": str(tracking_code)},
            )

    def _clear_oracle_context(self, session: Session) -> None:
        """Reset Oracle VPD session context before returning connection to the pool."""
        if self._engine.dialect.name == "oracle":
            session.execute(text("BEGIN dropflow.dropflow_tenant_ctx.clear_context; END;"))

    @staticmethod
    def _ensure_tenant_exists(session: Session, tenant_id: TenantId) -> None:
        """Ensure tenant parent row exists to satisfy fk_orders_tenant."""
        tid = str(tenant_id)
        if session.get(TenantRecord, tid) is None:
            session.add(
                TenantRecord(
                    tenant_id=tid,
                    business_name=tid.replace("-", " ").replace("_", " ").title(),
                    contact_email=f"ops@{tid}.dropflow.local",
                    is_active=1,
                )
            )
            session.flush()

    @staticmethod
    def _to_domain(record: OrderRecord) -> Order:
        proof = None
        if record.delivery_method and record.delivered_at:
            proof = DeliveryProof(
                method=DeliveryMethod(record.delivery_method),
                courier_id=record.courier_id or "courier",
                verified_at=_ensure_utc(record.delivered_at),
                signature_data=record.signature_data,
            )

        return Order(
            id=record.id,
            tenant_id=TenantId(record.tenant_id),
            tracking_code=TrackingCode(record.tracking_code),
            status=OrderStatus(record.status),
            recipient=Recipient(
                full_name=record.recipient_name,
                phone=record.recipient_phone,
                email=record.recipient_email,
            ),
            address=Address(
                street=record.street,
                city=record.city,
                neighborhood=record.neighborhood,
                reference=record.reference,
            ),
            package_description=record.package_description,
            weight_kg=record.weight_kg,
            created_at=_ensure_utc(record.created_at),
            updated_at=_ensure_utc(record.updated_at),
            otp_code=OTPCode(record.otp_code) if record.otp_code else None,
            otp_expires_at=_ensure_utc(record.otp_expires_at) if record.otp_expires_at else None,
            delivery_proof=proof,
        )

    def save(self, order: Order) -> Order:
        with self._session_factory() as session:
            try:
                self._ensure_tenant_exists(session, order.tenant_id)
                self._apply_tenant_context(session, order.tenant_id)
                record = OrderRecord(
                    id=order.id,
                    tenant_id=str(order.tenant_id),
                    tracking_code=str(order.tracking_code),
                    status=order.status.value,
                    recipient_name=order.recipient.full_name,
                    recipient_phone=order.recipient.phone,
                    recipient_email=order.recipient.email,
                    street=order.address.street,
                    city=order.address.city,
                    neighborhood=order.address.neighborhood,
                    reference=order.address.reference,
                    package_description=order.package_description,
                    weight_kg=order.weight_kg,
                    created_at=order.created_at,
                    updated_at=order.updated_at,
                    otp_code=str(order.otp_code) if order.otp_code else None,
                    otp_expires_at=order.otp_expires_at,
                    delivery_method=(
                        order.delivery_proof.method.value if order.delivery_proof else None
                    ),
                    courier_id=order.delivery_proof.courier_id if order.delivery_proof else None,
                    signature_data=(
                        order.delivery_proof.signature_data if order.delivery_proof else None
                    ),
                    delivered_at=(
                        order.delivery_proof.verified_at if order.delivery_proof else None
                    ),
                )
                session.add(record)
                session.commit()
                return self._to_domain(record)
            finally:
                self._clear_oracle_context(session)

    def update(self, order: Order) -> Order:
        with self._session_factory() as session:
            try:
                self._apply_tenant_context(session, order.tenant_id)
                stmt = select(OrderRecord).where(
                    OrderRecord.tenant_id == str(order.tenant_id),
                    OrderRecord.id == order.id,
                )
                record = session.scalar(stmt)
                if record is None:
                    raise KeyError(f"Order {order.id} not found for tenant {order.tenant_id}")
                record.status = order.status.value
                record.updated_at = order.updated_at
                record.otp_code = str(order.otp_code) if order.otp_code else None
                record.otp_expires_at = order.otp_expires_at
                if order.delivery_proof is not None:
                    record.delivery_method = order.delivery_proof.method.value
                    record.courier_id = order.delivery_proof.courier_id
                    record.signature_data = order.delivery_proof.signature_data
                    record.delivered_at = order.delivery_proof.verified_at
                session.commit()
                return self._to_domain(record)
            finally:
                self._clear_oracle_context(session)

    def get_by_id(self, tenant_id: TenantId, order_id: str) -> Order | None:
        with self._session_factory() as session:
            try:
                self._apply_tenant_context(session, tenant_id)
                stmt = select(OrderRecord).where(
                    OrderRecord.tenant_id == str(tenant_id),
                    OrderRecord.id == order_id,
                )
                record = session.scalar(stmt)
                return self._to_domain(record) if record is not None else None
            finally:
                self._clear_oracle_context(session)

    def get_by_tracking_code(self, tracking_code: TrackingCode) -> Order | None:
        with self._session_factory() as session:
            try:
                self._apply_public_tracking_context(session, tracking_code)
                stmt = select(OrderRecord).where(OrderRecord.tracking_code == str(tracking_code))
                record = session.scalar(stmt)
                return self._to_domain(record) if record is not None else None
            finally:
                self._clear_oracle_context(session)

    def list_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        with self._session_factory() as session:
            try:
                self._apply_tenant_context(session, tenant_id)
                stmt = select(OrderRecord).where(OrderRecord.tenant_id == str(tenant_id))
                if status is not None:
                    stmt = stmt.where(OrderRecord.status == status.value)
                stmt = stmt.order_by(OrderRecord.created_at.desc()).offset(offset).limit(limit)
                records = session.scalars(stmt).all()
                return [self._to_domain(rec) for rec in records]
            finally:
                self._clear_oracle_context(session)
