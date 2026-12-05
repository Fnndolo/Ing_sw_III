"""Tenant (PyME merchant) registered in the DropFlow platform."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.value_objects.email_address import EmailAddress
from app.domain.value_objects.tenant_id import TenantId


@dataclass(slots=True)
class Tenant:
    """Isolated merchant account; every order and user belongs to exactly one tenant."""

    tenant_id: TenantId
    business_name: str
    contact_email: str
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        name = self.business_name.strip()
        if not 2 <= len(name) <= 150:
            raise ValueError("Tenant business_name must have between 2 and 150 characters.")
        self.business_name = name
        self.contact_email = str(EmailAddress(self.contact_email))
