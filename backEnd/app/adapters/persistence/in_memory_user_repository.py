"""In-memory users and tenants for tests and local development without Oracle."""

from copy import deepcopy

from app.domain.entities.auth import UserRole
from app.domain.entities.tenant import Tenant
from app.domain.entities.user import User
from app.domain.exceptions import EmailAlreadyRegisteredError, TenantAlreadyExistsError
from app.domain.value_objects.email_address import EmailAddress
from app.domain.value_objects.tenant_id import TenantId


class InMemoryUserRepository:
    """UserRepositoryPort with the same uniqueness and tenant rules as the SQL adapter."""

    def __init__(self) -> None:
        self._users: dict[str, User] = {}

    def save(self, user: User) -> User:
        if user.id in self._users or any(u.email == user.email for u in self._users.values()):
            raise EmailAlreadyRegisteredError(f"Email '{user.email}' is already registered.")
        self._users[user.id] = deepcopy(user)
        return deepcopy(user)

    def update(self, user: User) -> User:
        stored = self._users.get(user.id)
        if stored is None or stored.tenant_id != user.tenant_id:
            raise KeyError(f"User {user.id} not found for tenant {user.tenant_id}")
        self._users[user.id] = deepcopy(user)
        return deepcopy(user)

    def get_by_id(self, tenant_id: TenantId, user_id: str) -> User | None:
        found = self._users.get(user_id)
        if found is None or found.tenant_id != tenant_id:
            return None
        return deepcopy(found)

    def get_by_email(self, email: str) -> User | None:
        try:
            normalized = str(EmailAddress(email))
        except ValueError:
            return None
        found = next((u for u in self._users.values() if u.email == normalized), None)
        return deepcopy(found) if found is not None else None

    def list_by_tenant(self, tenant_id: TenantId, role: UserRole | None = None) -> list[User]:
        users = [
            deepcopy(u)
            for u in self._users.values()
            if u.tenant_id == tenant_id and (role is None or u.role == role)
        ]
        return sorted(users, key=lambda u: (u.full_name.lower(), u.id))


class InMemoryTenantRepository:
    """TenantRepositoryPort backed by a dictionary."""

    def __init__(self) -> None:
        self._tenants: dict[str, Tenant] = {}

    def save(self, tenant: Tenant) -> Tenant:
        key = str(tenant.tenant_id)
        if key in self._tenants:
            raise TenantAlreadyExistsError(f"Tenant '{key}' already exists.")
        self._tenants[key] = deepcopy(tenant)
        return deepcopy(tenant)

    def get(self, tenant_id: TenantId) -> Tenant | None:
        found = self._tenants.get(str(tenant_id))
        return deepcopy(found) if found is not None else None
