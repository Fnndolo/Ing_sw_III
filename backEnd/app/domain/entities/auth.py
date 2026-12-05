"""Authentication and RBAC domain entities."""

from dataclasses import dataclass
from enum import StrEnum

from app.domain.value_objects.tenant_id import TenantId


class UserRole(StrEnum):
    """Authorized roles inside a DropFlow tenant."""

    ADMIN = "ADMIN"
    COURIER = "COURIER"


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Verified identity and tenant boundary extracted from a signed JWT."""

    subject: str
    tenant_id: TenantId
    role: UserRole
    display_name: str = ""

    def __post_init__(self) -> None:
        cleaned = self.subject.strip()
        if not cleaned:
            raise ValueError("AuthContext subject must not be empty.")
        object.__setattr__(self, "subject", cleaned)
        object.__setattr__(self, "display_name", self.display_name.strip())
