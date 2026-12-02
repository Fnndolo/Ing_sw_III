"""Core shipping order domain entities and state transition invariants."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from app.domain.exceptions import InvalidStateTransitionError
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode


class OrderStatus(StrEnum):
    """Lifecycle states of a last-mile delivery order."""

    CREATED = "CREATED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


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

    def __post_init__(self) -> None:
        desc = self.package_description.strip()
        if len(desc) < 3:
            raise ValueError("package_description must have at least 3 characters.")
        if self.weight_kg <= 0 or self.weight_kg > 100:
            raise ValueError("weight_kg must be between 0 and 100 kg.")
        self.package_description = desc

    def transition_to(self, target: OrderStatus) -> None:
        """Advance order status if the state machine permits it."""
        if target not in _ALLOWED_TRANSITIONS[self.status]:
            raise InvalidStateTransitionError(
                f"Cannot transition order from {self.status.value} to {target.value}."
            )
        self.status = target
        self.updated_at = datetime.now(UTC)
