"""SQLAlchemy multitenant repository adapter for Oracle 21c XE (and SQLite in tests)."""

from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import Engine, Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.persistence.oracle_context import (
    ORACLE_PARENT_KEY_NOT_FOUND,
    apply_public_tracking_context,
    apply_tenant_context,
)
from app.adapters.persistence.sqlalchemy_models import Base, OrderEventRecord, OrderRecord
from app.domain.entities.order import (
    Address,
    DeliveryMethod,
    DeliveryProof,
    Order,
    OrderEvent,
    OrderEventType,
    OrderStatus,
    Recipient,
)
from app.domain.exceptions import UnknownTenantError
from app.domain.value_objects.otp_code import OTPCode
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode
from app.ports.output.order_repository import OrderStatsRow


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def is_unknown_tenant_violation(exc: IntegrityError) -> bool:
    """True when Oracle rejected an order because its tenant is not in dropflow.tenants."""
    return ORACLE_PARENT_KEY_NOT_FOUND in str(exc.orig)


# Breaks ties between events stored at the same instant: rows written while timestamps were
# truncated to whole seconds, or backfilled by migration 005 from the order's own dates.
_LIFECYCLE_RANK = {
    OrderEventType.CREATED.value: 0,
    OrderEventType.ASSIGNED.value: 1,
    OrderEventType.OTP_ISSUED.value: 2,
    OrderEventType.IN_TRANSIT.value: 3,
    OrderEventType.DELIVERED.value: 4,
    OrderEventType.CANCELLED.value: 4,
}


def _timeline_key(record: OrderEventRecord) -> tuple[datetime, int]:
    return _ensure_utc(record.occurred_at), _LIFECYCLE_RANK.get(record.event_type, 5)


def _event_to_record(order: Order, event: OrderEvent) -> OrderEventRecord:
    return OrderEventRecord(
        id=event.id,
        order_id=order.id,
        tenant_id=str(order.tenant_id),
        event_type=event.event_type.value,
        actor=event.actor,
        detail=event.detail or None,
        occurred_at=event.occurred_at,
    )


def _event_to_domain(record: OrderEventRecord) -> OrderEvent:
    return OrderEvent(
        id=record.id,
        event_type=OrderEventType(record.event_type),
        occurred_at=_ensure_utc(record.occurred_at),
        actor=record.actor,
        detail=record.detail or "",  # Oracle stores '' as NULL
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
        apply_tenant_context(session, self._engine, str(tenant_id))

    @staticmethod
    def _to_domain(
        record: OrderRecord,
        events: Iterable[OrderEventRecord] = (),
    ) -> Order:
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
            # Oracle stores '' as NULL, so optional text columns come back as None.
            address=Address(
                street=record.street,
                city=record.city,
                neighborhood=record.neighborhood or "",
                reference=record.reference or "",
            ),
            package_description=record.package_description,
            weight_kg=record.weight_kg,
            created_at=_ensure_utc(record.created_at),
            updated_at=_ensure_utc(record.updated_at),
            otp_code=OTPCode(record.otp_code) if record.otp_code else None,
            otp_expires_at=_ensure_utc(record.otp_expires_at) if record.otp_expires_at else None,
            delivery_proof=proof,
            assigned_courier_id=record.assigned_courier_id,
            events=[_event_to_domain(event) for event in events],
        )

    @staticmethod
    def _load_events(session: Session, order_id: str) -> list[OrderEventRecord]:
        stmt = select(OrderEventRecord).where(OrderEventRecord.order_id == order_id)
        return sorted(session.scalars(stmt).all(), key=_timeline_key)

    def save(self, order: Order) -> Order:
        with self._session_factory() as session:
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
                delivery_method=order.delivery_proof.method.value if order.delivery_proof else None,
                courier_id=order.delivery_proof.courier_id if order.delivery_proof else None,
                signature_data=(
                    order.delivery_proof.signature_data if order.delivery_proof else None
                ),
                delivered_at=order.delivery_proof.verified_at if order.delivery_proof else None,
                assigned_courier_id=order.assigned_courier_id,
            )
            event_records = [_event_to_record(order, event) for event in order.events]
            session.add(record)
            try:
                session.flush()  # parent row first: order_events has an FK to orders
                session.add_all(event_records)
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                if is_unknown_tenant_violation(exc):
                    raise UnknownTenantError(
                        f"Tenant '{order.tenant_id}' is not registered in DropFlow."
                    ) from exc
                raise
            return self._to_domain(record, event_records)

    def update(self, order: Order) -> Order:
        with self._session_factory() as session:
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
            record.assigned_courier_id = order.assigned_courier_id
            if order.delivery_proof is not None:
                record.delivery_method = order.delivery_proof.method.value
                record.courier_id = order.delivery_proof.courier_id
                record.signature_data = order.delivery_proof.signature_data
                record.delivered_at = order.delivery_proof.verified_at

            stored_ids = {event.id for event in self._load_events(session, order.id)}
            session.add_all(
                _event_to_record(order, event)
                for event in order.events
                if event.id not in stored_ids
            )
            session.flush()
            # Read the timeline before COMMIT: afterwards the session may hand the pooled
            # connection back (the checkin hook clears the VPD context).
            events = self._load_events(session, order.id)
            session.commit()
            return self._to_domain(record, events)

    def get_by_id(self, tenant_id: TenantId, order_id: str) -> Order | None:
        with self._session_factory() as session:
            self._apply_tenant_context(session, tenant_id)
            stmt = select(OrderRecord).where(
                OrderRecord.tenant_id == str(tenant_id),
                OrderRecord.id == order_id,
            )
            record = session.scalar(stmt)
            if record is None:
                return None
            return self._to_domain(record, self._load_events(session, record.id))

    def get_by_tracking_code(self, tracking_code: TrackingCode) -> Order | None:
        with self._session_factory() as session:
            apply_public_tracking_context(session, self._engine, str(tracking_code))
            stmt = select(OrderRecord).where(OrderRecord.tracking_code == str(tracking_code))
            record = session.scalar(stmt)
            if record is None:
                return None
            return self._to_domain(record, self._load_events(session, record.id))

    @staticmethod
    def _filtered(
        stmt: Select,
        tenant_id: TenantId,
        status: OrderStatus | None,
        search: str | None,
        courier_id: str | None,
    ) -> Select:
        stmt = stmt.where(OrderRecord.tenant_id == str(tenant_id))
        if status is not None:
            stmt = stmt.where(OrderRecord.status == status.value)
        if courier_id is not None:
            stmt = stmt.where(OrderRecord.assigned_courier_id == courier_id)
        term = (search or "").strip().lower()
        if term:
            stmt = stmt.where(
                or_(
                    *(
                        func.lower(column).contains(term, autoescape=True)
                        for column in (
                            OrderRecord.tracking_code,
                            OrderRecord.recipient_name,
                            OrderRecord.recipient_phone,
                            OrderRecord.city,
                            OrderRecord.neighborhood,
                        )
                    )
                )
            )
        return stmt

    def list_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        courier_id: str | None = None,
    ) -> list[Order]:
        with self._session_factory() as session:
            self._apply_tenant_context(session, tenant_id)
            stmt = self._filtered(select(OrderRecord), tenant_id, status, search, courier_id)
            stmt = (
                stmt.order_by(OrderRecord.created_at.desc(), OrderRecord.id)
                .offset(offset)
                .limit(limit)
            )
            records = session.scalars(stmt).all()
            return [self._to_domain(rec) for rec in records]

    def count_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        search: str | None = None,
        courier_id: str | None = None,
    ) -> int:
        with self._session_factory() as session:
            self._apply_tenant_context(session, tenant_id)
            stmt = self._filtered(
                select(func.count(OrderRecord.id)), tenant_id, status, search, courier_id
            )
            return int(session.scalar(stmt) or 0)

    def stats_rows(self, tenant_id: TenantId) -> list[OrderStatsRow]:
        with self._session_factory() as session:
            self._apply_tenant_context(session, tenant_id)
            stmt = select(
                OrderRecord.status,
                OrderRecord.city,
                OrderRecord.neighborhood,
                OrderRecord.created_at,
                OrderRecord.delivered_at,
                OrderRecord.assigned_courier_id,
                OrderRecord.courier_id,
            ).where(OrderRecord.tenant_id == str(tenant_id))
            return [
                OrderStatsRow(
                    status=OrderStatus(row.status),
                    city=row.city,
                    neighborhood=row.neighborhood or "",  # Oracle stores '' as NULL
                    created_at=_ensure_utc(row.created_at),
                    delivered_at=_ensure_utc(row.delivered_at) if row.delivered_at else None,
                    assigned_courier_id=row.assigned_courier_id,
                    delivered_by=row.courier_id,
                )
                for row in session.execute(stmt)
            ]
