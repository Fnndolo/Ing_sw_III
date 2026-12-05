"""Core shipping order domain entities, delivery proofs, and state transitions."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from uuid import uuid4

from app.domain.exceptions import (
    InvalidDeliveryProofError,
    InvalidStateTransitionError,
    OTPExpiredError,
)
from app.domain.value_objects.otp_code import OTPCode
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode


class OrderStatus(StrEnum):
    """Lifecycle states of a last-mile delivery order."""

    CREATED = "CREATED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class DeliveryMethod(StrEnum):
    """Supported proof-of-delivery mechanisms."""

    SIGNATURE = "SIGNATURE"
    OTP = "OTP"


class OrderEventType(StrEnum):
    """Auditable milestones in the life of an order (timeline and public tracking)."""

    CREATED = "CREATED"
    ASSIGNED = "ASSIGNED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"
    OTP_ISSUED = "OTP_ISSUED"


# Events hidden from the unauthenticated public tracking page.
PRIVATE_EVENT_TYPES = frozenset({OrderEventType.OTP_ISSUED})


_STATUS_EVENT: dict[OrderStatus, OrderEventType] = {
    OrderStatus.CREATED: OrderEventType.CREATED,
    OrderStatus.IN_TRANSIT: OrderEventType.IN_TRANSIT,
    OrderStatus.DELIVERED: OrderEventType.DELIVERED,
    OrderStatus.CANCELLED: OrderEventType.CANCELLED,
}

_OPEN_STATUSES = frozenset({OrderStatus.CREATED, OrderStatus.IN_TRANSIT})

_ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.CREATED: {OrderStatus.IN_TRANSIT, OrderStatus.CANCELLED},
    OrderStatus.IN_TRANSIT: {OrderStatus.DELIVERED, OrderStatus.CANCELLED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}


@dataclass(frozen=True, slots=True)
class Recipient:
    """End-customer receiving the package."""

    full_name: str
    phone: str
    email: str | None = None

    def __post_init__(self) -> None:
        name = self.full_name.strip()
        phone = self.phone.strip()
        if len(name) < 2:
            raise ValueError("Recipient full_name must have at least 2 characters.")
        if len(phone) < 7:
            raise ValueError("Recipient phone must have at least 7 characters.")
        object.__setattr__(self, "full_name", name)
        object.__setattr__(self, "phone", phone)
        if self.email is not None:
            cleaned = self.email.strip().lower()
            object.__setattr__(self, "email", cleaned or None)


@dataclass(frozen=True, slots=True)
class Address:
    """Delivery address within the local city zone."""

    street: str
    city: str
    neighborhood: str = ""
    reference: str = ""

    def __post_init__(self) -> None:
        street = self.street.strip()
        city = self.city.strip()
        if len(street) < 5:
            raise ValueError("Address street must have at least 5 characters.")
        if len(city) < 2:
            raise ValueError("Address city must have at least 2 characters.")
        object.__setattr__(self, "street", street)
        object.__setattr__(self, "city", city)
        object.__setattr__(self, "neighborhood", self.neighborhood.strip())
        object.__setattr__(self, "reference", self.reference.strip())


@dataclass(frozen=True, slots=True)
class DeliveryProof:
    """Certified proof of package handoff (digital signature or OTP)."""

    method: DeliveryMethod
    courier_id: str
    verified_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    signature_data: str | None = None


@dataclass(frozen=True, slots=True)
class OrderEvent:
    """Immutable audit entry; `actor` is the display name captured when it happened."""

    event_type: OrderEventType
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    actor: str | None = None
    detail: str = ""
    id: str = field(default_factory=lambda: str(uuid4()))


@dataclass(slots=True)
class Order:
    """Aggregate root representing a tenant-scoped delivery order."""

    tenant_id: TenantId
    recipient: Recipient
    address: Address
    package_description: str
    weight_kg: float = 1.0
    id: str = field(default_factory=lambda: str(uuid4()))
    tracking_code: TrackingCode = field(default_factory=TrackingCode.generate)
    status: OrderStatus = OrderStatus.CREATED
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    otp_code: OTPCode | None = None
    otp_expires_at: datetime | None = None
    delivery_proof: DeliveryProof | None = None
    assigned_courier_id: str | None = None
    events: list[OrderEvent] = field(default_factory=list)

    def __post_init__(self) -> None:
        desc = self.package_description.strip()
        if len(desc) < 3:
            raise ValueError("package_description must have at least 3 characters.")
        if self.weight_kg <= 0 or self.weight_kg > 100:
            raise ValueError("weight_kg must be between 0 and 100 kg.")
        self.package_description = desc

    @property
    def is_open(self) -> bool:
        """True while the package can still be assigned, moved or delivered."""
        return self.status in _OPEN_STATUSES

    def record_event(
        self,
        event_type: OrderEventType,
        actor: str | None = None,
        detail: str = "",
        occurred_at: datetime | None = None,
    ) -> OrderEvent:
        """Append an audit event; timestamps stay strictly increasing within the order."""
        moment = occurred_at or datetime.now(UTC)
        if self.events and moment <= self.events[-1].occurred_at:
            # Two actions in the same request (e.g. claim + start route) must keep their order.
            moment = self.events[-1].occurred_at + timedelta(microseconds=1)
        event = OrderEvent(
            event_type=event_type,
            occurred_at=moment,
            actor=(actor or "").strip() or None,
            detail=detail.strip(),
        )
        self.events.append(event)
        return event

    def transition_to(
        self,
        target: OrderStatus,
        actor: str | None = None,
        note: str = "",
    ) -> None:
        """Advance order status if the state machine permits it, recording the event."""
        if target not in _ALLOWED_TRANSITIONS[self.status]:
            raise InvalidStateTransitionError(
                f"Cannot transition order from {self.status.value} to {target.value}."
            )
        self.status = target
        self.updated_at = datetime.now(UTC)
        self.record_event(_STATUS_EVENT[target], actor, note, self.updated_at)

    def assign_courier(
        self,
        courier_id: str,
        courier_name: str,
        actor: str | None = None,
    ) -> None:
        """Hand an open order to a courier (re-assignment allowed while it is open)."""
        if not self.is_open:
            raise InvalidStateTransitionError(
                f"Cannot assign a courier to an order in {self.status.value} state."
            )
        cleaned = courier_id.strip()
        if not cleaned:
            raise ValueError("courier_id must not be empty.")
        self.assigned_courier_id = cleaned
        self.updated_at = datetime.now(UTC)
        self.record_event(OrderEventType.ASSIGNED, actor, courier_name, self.updated_at)

    def issue_delivery_otp(self, ttl_minutes: int = 30, actor: str | None = None) -> OTPCode:
        """Generate a temporary 4-digit OTP for recipient handoff verification."""
        if self.status in (OrderStatus.DELIVERED, OrderStatus.CANCELLED):
            raise InvalidStateTransitionError(
                f"Cannot issue OTP for order in {self.status.value} state."
            )
        self.otp_code = OTPCode.generate()
        self.otp_expires_at = datetime.now(UTC) + timedelta(minutes=ttl_minutes)
        self.updated_at = datetime.now(UTC)
        self.record_event(OrderEventType.OTP_ISSUED, actor, "", self.updated_at)
        return self.otp_code

    def complete_delivery_with_signature(
        self,
        signature_data: str,
        courier_id: str,
        actor: str | None = None,
    ) -> None:
        """Validate non-empty signature payload and mark order as DELIVERED."""
        cleaned = signature_data.strip()
        if len(cleaned) < 20:
            raise InvalidDeliveryProofError(
                "Digital signature payload is empty or too short to be valid."
            )
        self.transition_to(OrderStatus.DELIVERED, actor, "Firma digital")
        self.delivery_proof = DeliveryProof(
            method=DeliveryMethod.SIGNATURE,
            courier_id=courier_id.strip() or "courier",
            verified_at=self.updated_at,
            signature_data=cleaned,
        )

    def complete_delivery_with_otp(
        self,
        candidate_otp: str,
        courier_id: str,
        now: datetime | None = None,
        actor: str | None = None,
    ) -> None:
        """Verify 4-digit OTP code and expiration before marking order as DELIVERED."""
        if self.otp_code is None or self.otp_expires_at is None:
            raise InvalidDeliveryProofError(
                "No active delivery OTP has been issued for this order."
            )
        check_time = now or datetime.now(UTC)
        if check_time > self.otp_expires_at:
            raise OTPExpiredError("Delivery OTP has expired.")
        if not self.otp_code.matches(candidate_otp):
            raise InvalidDeliveryProofError("Invalid delivery OTP code.")

        self.transition_to(OrderStatus.DELIVERED, actor, "Código OTP")
        self.delivery_proof = DeliveryProof(
            method=DeliveryMethod.OTP,
            courier_id=courier_id.strip() or "courier",
            verified_at=self.updated_at,
        )
        self.otp_code = None
        self.otp_expires_at = None
