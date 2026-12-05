"""In-memory tenant-isolated OrderRepository adapter for fast tests and local dev."""

from copy import deepcopy

from app.domain.entities.order import Order, OrderStatus
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode
from app.ports.output.order_repository import OrderStatsRow


def _matches(order: Order, term: str) -> bool:
    haystack = (
        str(order.tracking_code),
        order.recipient.full_name,
        order.recipient.phone,
        order.address.city,
        order.address.neighborhood,
    )
    return any(term in value.lower() for value in haystack)


class InMemoryOrderRepository:
    """Thread-safe-enough in-memory store strictly partitioned by tenant_id."""

    def __init__(self) -> None:
        self._orders: dict[tuple[str, str], Order] = {}
        self._tracking_index: dict[str, tuple[str, str]] = {}

    def save(self, order: Order) -> Order:
        key = (str(order.tenant_id), order.id)
        stored = deepcopy(order)
        self._orders[key] = stored
        self._tracking_index[str(order.tracking_code)] = key
        return deepcopy(stored)

    def update(self, order: Order) -> Order:
        key = (str(order.tenant_id), order.id)
        if key not in self._orders:
            raise KeyError(f"Order {order.id} does not exist in tenant {order.tenant_id}")
        stored = deepcopy(order)
        self._orders[key] = stored
        return deepcopy(stored)

    def get_by_id(self, tenant_id: TenantId, order_id: str) -> Order | None:
        found = self._orders.get((str(tenant_id), order_id))
        return deepcopy(found) if found is not None else None

    def get_by_tracking_code(self, tracking_code: TrackingCode) -> Order | None:
        key = self._tracking_index.get(str(tracking_code))
        if key is None:
            return None
        found = self._orders.get(key)
        return deepcopy(found) if found is not None else None

    def _filtered(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None,
        search: str | None,
        courier_id: str | None,
    ) -> list[Order]:
        tenant_key = str(tenant_id)
        term = (search or "").strip().lower()
        return [
            order
            for (t_id, _), order in self._orders.items()
            if t_id == tenant_key
            and (status is None or order.status == status)
            and (courier_id is None or order.assigned_courier_id == courier_id)
            and (not term or _matches(order, term))
        ]

    def list_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        courier_id: str | None = None,
    ) -> list[Order]:
        items = sorted(
            self._filtered(tenant_id, status, search, courier_id),
            key=lambda o: o.created_at,
            reverse=True,
        )
        page = [deepcopy(order) for order in items[offset : offset + limit]]
        for order in page:
            order.events = []  # same contract as the SQL adapter: listings skip the timeline
        return page

    def count_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        search: str | None = None,
        courier_id: str | None = None,
    ) -> int:
        return len(self._filtered(tenant_id, status, search, courier_id))

    def stats_rows(self, tenant_id: TenantId) -> list[OrderStatsRow]:
        return [
            OrderStatsRow(
                status=order.status,
                city=order.address.city,
                neighborhood=order.address.neighborhood,
                created_at=order.created_at,
                delivered_at=order.delivery_proof.verified_at if order.delivery_proof else None,
                assigned_courier_id=order.assigned_courier_id,
                delivered_by=order.delivery_proof.courier_id if order.delivery_proof else None,
            )
            for order in self._filtered(tenant_id, None, None, None)
        ]
