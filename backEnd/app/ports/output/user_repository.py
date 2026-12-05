"""Output port for platform users (merchant admins and couriers)."""

from typing import Protocol

from app.domain.entities.auth import UserRole
from app.domain.entities.user import User
from app.domain.value_objects.tenant_id import TenantId


class UserRepositoryPort(Protocol):
    """User persistence. Every lookup except `get_by_email` is scoped to one tenant."""

    def save(self, user: User) -> User:
        """Persist a new user; raises EmailAlreadyRegisteredError on a duplicate e-mail."""
        ...

    def update(self, user: User) -> User:
        """Persist profile/activation changes of an existing tenant user."""
        ...

    def get_by_id(self, tenant_id: TenantId, user_id: str) -> User | None:
        """Return the user only if it belongs to tenant_id."""
        ...

    def get_by_email(self, email: str) -> User | None:
        """Global lookup used by login and uniqueness checks (e-mail is unique platform-wide)."""
        ...

    def list_by_tenant(self, tenant_id: TenantId, role: UserRole | None = None) -> list[User]:
        """List users of tenant_id ordered by full name."""
        ...
