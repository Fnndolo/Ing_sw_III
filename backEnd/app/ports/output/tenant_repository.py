"""Output port for registered merchants (tenants)."""

from typing import Protocol

from app.domain.entities.tenant import Tenant
from app.domain.value_objects.tenant_id import TenantId


class TenantRepositoryPort(Protocol):
    """Tenant persistence."""

    def save(self, tenant: Tenant) -> Tenant:
        """Persist a new tenant; raises TenantAlreadyExistsError if the id is taken."""
        ...

    def get(self, tenant_id: TenantId) -> Tenant | None:
        """Return the tenant or None."""
        ...
