"""Output port for tenant-isolated Order persistence."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.domain.entities.order import Order, OrderStatus
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode


@dataclass(frozen=True, slots=True)
class OrderStatsRow:
    """Lightweight projection used by the dashboard (no signature CLOB, no events)."""

    status: OrderStatus
    city: str
    neighborhood: str
    created_at: datetime
    delivered_at: datetime | None
    assigned_courier_id: str | None
    delivered_by: str | None


class OrderRepositoryPort(Protocol):
    """Repository contract guaranteeing strict tenant boundaries."""

    def save(self, order: Order) -> Order:
        """Persist a new order (and its events) within its tenant scope."""
        ...

    def update(self, order: Order) -> Order:
        """Persist state mutations and append any new events of a tenant-owned order."""
        ...

    def get_by_id(self, tenant_id: TenantId, order_id: str) -> Order | None:
        """Return an order (with its event timeline) only if it belongs to tenant_id."""
        ...

    def get_by_tracking_code(self, tracking_code: TrackingCode) -> Order | None:
        """Look up an order (with its event timeline) by its public tracking code."""
        ...

    def list_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        courier_id: str | None = None,
    ) -> list[Order]:
        """List orders of tenant_id, newest first. Events are not loaded (empty list).

        `search` matches (case-insensitive substring) tracking code, recipient name and
        phone, city and neighborhood; `courier_id` keeps orders assigned to that courier.
        """
        ...

    def count_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        search: str | None = None,
        courier_id: str | None = None,
    ) -> int:
        """Count the orders `list_by_tenant` would return without pagination."""
        ...

    def stats_rows(self, tenant_id: TenantId) -> list[OrderStatsRow]:
        """Return one lightweight row per order of tenant_id for dashboard metrics."""
        ...
