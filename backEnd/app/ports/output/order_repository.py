"""Output port for tenant-isolated Order persistence."""

from typing import Protocol

from app.domain.entities.order import Order, OrderStatus
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode


class OrderRepositoryPort(Protocol):
    """Repository contract guaranteeing strict tenant boundaries."""

    def save(self, order: Order) -> Order:
        """Persist a new order within its tenant scope."""
        ...

    def update(self, order: Order) -> Order:
        """Persist state mutations for an existing tenant-owned order."""
        ...

    def get_by_id(self, tenant_id: TenantId, order_id: str) -> Order | None:
        """Return an order only if it exists AND belongs to tenant_id."""
        ...

    def get_by_tracking_code(self, tracking_code: TrackingCode) -> Order | None:
        """Look up an order by its globally unique public tracking code."""
        ...

    def list_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        """List orders belonging exclusively to tenant_id, newest first."""
        ...
