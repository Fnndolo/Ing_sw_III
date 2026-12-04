"""In-memory tenant-isolated OrderRepository adapter for fast tests and local dev."""

from copy import deepcopy

from app.domain.entities.order import Order, OrderStatus
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode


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

    def list_by_tenant(
        self,
        tenant_id: TenantId,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        tenant_key = str(tenant_id)
        items = [
            deepcopy(order)
            for (t_id, _), order in self._orders.items()
            if t_id == tenant_key and (status is None or order.status == status)
        ]
        items.sort(key=lambda o: o.created_at, reverse=True)
        return items[offset : offset + limit]
