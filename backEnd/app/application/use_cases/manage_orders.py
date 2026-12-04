"""Application use cases for tenant-scoped shipping orders."""

from dataclasses import dataclass

from app.domain.entities.order import Address, Order, OrderStatus, Recipient
from app.domain.exceptions import OrderNotFoundError
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort


@dataclass(frozen=True, slots=True)
class CreateOrderCommand:
    """Input DTO for creating a delivery order."""

    tenant_id: str
    recipient_name: str
    recipient_phone: str
    recipient_email: str | None
    street: str
    city: str
    neighborhood: str
    reference: str
    package_description: str
    weight_kg: float = 1.0


class CreateOrderUseCase:
    """Create and persist a new delivery order for a PyME tenant."""

    def __init__(self, repository: OrderRepositoryPort) -> None:
        self._repository = repository

    def execute(self, cmd: CreateOrderCommand) -> Order:
        order = Order(
            tenant_id=TenantId(cmd.tenant_id),
            recipient=Recipient(
                full_name=cmd.recipient_name,
                phone=cmd.recipient_phone,
                email=cmd.recipient_email,
            ),
            address=Address(
                street=cmd.street,
                city=cmd.city,
                neighborhood=cmd.neighborhood,
                reference=cmd.reference,
            ),
            package_description=cmd.package_description,
            weight_kg=cmd.weight_kg,
        )
        return self._repository.save(order)


class ListOrdersUseCase:
    """List orders belonging exclusively to the active tenant."""

    def __init__(self, repository: OrderRepositoryPort) -> None:
        self._repository = repository

    def execute(
        self,
        tenant_id: str,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        return self._repository.list_by_tenant(
            tenant_id=TenantId(tenant_id),
            status=status,
            limit=limit,
            offset=offset,
        )


class GetOrderUseCase:
    """Fetch a single order verifying tenant ownership."""

    def __init__(self, repository: OrderRepositoryPort) -> None:
        self._repository = repository

    def execute(self, tenant_id: str, order_id: str) -> Order:
        order = self._repository.get_by_id(TenantId(tenant_id), order_id)
        if order is None:
            raise OrderNotFoundError(f"Order '{order_id}' not found for tenant '{tenant_id}'.")
        return order


class UpdateOrderStatusUseCase:
    """Transition an order's status and invalidate public tracking cache."""

    def __init__(
        self,
        repository: OrderRepositoryPort,
        cache: CachePort | None = None,
    ) -> None:
        self._repository = repository
        self._cache = cache

    def execute(self, tenant_id: str, order_id: str, target_status: OrderStatus) -> Order:
        order = self._repository.get_by_id(TenantId(tenant_id), order_id)
        if order is None:
            raise OrderNotFoundError(f"Order '{order_id}' not found for tenant '{tenant_id}'.")
        order.transition_to(target_status)
        updated = self._repository.update(order)
        if self._cache is not None:
            self._cache.delete(f"track:{updated.tracking_code}")
        return updated
