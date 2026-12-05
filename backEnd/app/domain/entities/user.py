"""Platform users: merchant administrators and couriers, always bound to one tenant."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

from app.domain.entities.auth import UserRole
from app.domain.value_objects.email_address import EmailAddress
from app.domain.value_objects.tenant_id import TenantId


def _clean_name(full_name: str) -> str:
    name = full_name.strip()
    if not 2 <= len(name) <= 120:
        raise ValueError("User full_name must have between 2 and 120 characters.")
    return name


def _clean_phone(phone: str | None) -> str | None:
    if phone is None:
        return None
    cleaned = phone.strip()
    if not cleaned:
        return None
    if not 7 <= len(cleaned) <= 30:
        raise ValueError("User phone must have between 7 and 30 characters.")
    return cleaned


@dataclass(slots=True)
class User:
    """Account that can sign in to DropFlow. `password_hash` never leaves the backend."""

    tenant_id: TenantId
    email: str
    full_name: str
    role: UserRole
    password_hash: str
    phone: str | None = None
    is_active: bool = True
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        self.email = str(EmailAddress(self.email))
        self.full_name = _clean_name(self.full_name)
        self.phone = _clean_phone(self.phone)
        if not self.password_hash:
            raise ValueError("User password_hash must not be empty.")

    @property
    def is_courier(self) -> bool:
        return self.role == UserRole.COURIER

    def update_profile(self, full_name: str | None = None, phone: str | None = None) -> None:
        """Change display data; `phone=""` removes the phone number."""
        if full_name is not None:
            self.full_name = _clean_name(full_name)
        if phone is not None:
            self.phone = _clean_phone(phone)

    def set_active(self, active: bool) -> None:
        self.is_active = active
