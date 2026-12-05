"""Application use cases for tenant-scoped shipping orders."""

from dataclasses import dataclass

from app.application.actor import Actor, ensure_order_visible, require_admin
from app.application.use_cases.public_tracking import tracking_cache_key
from app.domain.entities.order import (
    Address,
    Order,
    OrderEventType,
    OrderStatus,
    Recipient,
)
from app.domain.exceptions import (
    CourierUnavailableError,
    InvalidCourierError,
    OrderNotFoundError,
    PermissionDeniedError,
    UserNotFoundError,
)
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort
from app.ports.output.user_repository import UserRepositoryPort


def load_order(repository: OrderRepositoryPort, actor: Actor, order_id: str) -> Order:
    """Fetch an order of the actor's tenant, enforcing courier visibility."""
    order = repository.get_by_id(TenantId(actor.tenant_id), order_id)
    if order is None:
        raise OrderNotFoundError(f"Order '{order_id}' not found for tenant '{actor.tenant_id}'.")
    ensure_order_visible(order, actor)
    return order


def claim_if_unassigned(
    order: Order,
    actor: Actor,
    users: UserRepositoryPort | None,
) -> None:
    """A courier acting on an unassigned order takes it (only for real courier accounts)."""
    if not actor.is_courier or order.assigned_courier_id is not None or actor.user_id is None:
        return
    if users is None:
        return
    courier = users.get_by_id(TenantId(actor.tenant_id), actor.user_id)
    if courier is not None and courier.is_courier:
        order.assign_courier(courier.id, courier.full_name, actor=courier.full_name)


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
    actor: str | None = None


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
        order.record_event(OrderEventType.CREATED, cmd.actor, occurred_at=order.created_at)
        return self._repository.save(order)


@dataclass(frozen=True, slots=True)
class OrderPage:
    items: list[Order]
    total: int


class ListOrdersUseCase:
    """List orders of the active tenant; couriers only see the ones assigned to them."""

    def __init__(self, repository: OrderRepositoryPort) -> None:
        self._repository = repository

    def execute(
        self,
        actor: Actor,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        courier_id: str | None = None,
    ) -> OrderPage:
        tenant_id = TenantId(actor.tenant_id)
        if actor.is_courier:
            courier_id = actor.user_id or ""
        search = (search or "").strip() or None
        items = self._repository.list_by_tenant(
            tenant_id=tenant_id,
            status=status,
            limit=limit,
            offset=offset,
            search=search,
            courier_id=courier_id,
        )
        total = self._repository.count_by_tenant(
            tenant_id=tenant_id,
            status=status,
            search=search,
            courier_id=courier_id,
        )
        return OrderPage(items=items, total=total)


class GetOrderUseCase:
    """Fetch a single order verifying tenant ownership (and courier visibility)."""

    def __init__(self, repository: OrderRepositoryPort) -> None:
        self._repository = repository

    def execute(self, actor: Actor, order_id: str) -> Order:
        return load_order(self._repository, actor, order_id)


class UpdateOrderStatusUseCase:
    """Transition an order's status and invalidate public tracking cache."""

    def __init__(
        self,
        repository: OrderRepositoryPort,
        cache: CachePort | None = None,
        users: UserRepositoryPort | None = None,
    ) -> None:
        self._repository = repository
        self._cache = cache
        self._users = users

    def execute(
        self,
        actor: Actor,
        order_id: str,
        target_status: OrderStatus,
        note: str = "",
    ) -> Order:
        if actor.is_courier and target_status != OrderStatus.IN_TRANSIT:
            raise PermissionDeniedError(
                "Un repartidor solo puede marcar sus pedidos como EN CAMINO; "
                "la entrega se certifica con firma u OTP."
            )
        order = load_order(self._repository, actor, order_id)
        claim_if_unassigned(order, actor, self._users)
        order.transition_to(target_status, actor=actor.label, note=note)
        updated = self._repository.update(order)
        if self._cache is not None:
            self._cache.delete(tracking_cache_key(str(updated.tracking_code)))
        return updated


class AssignCourierUseCase:
    """Hand an open order to an active courier of the same tenant."""

    def __init__(
        self,
        repository: OrderRepositoryPort,
        users: UserRepositoryPort,
        cache: CachePort | None = None,
    ) -> None:
        self._repository = repository
        self._users = users
        self._cache = cache

    def execute(self, actor: Actor, order_id: str, courier_id: str) -> Order:
        require_admin(actor)
        order = load_order(self._repository, actor, order_id)
        courier = self._users.get_by_id(TenantId(actor.tenant_id), courier_id)
        if courier is None:
            raise UserNotFoundError("El repartidor no existe en este comercio.")
        if not courier.is_courier:
            raise InvalidCourierError("El usuario seleccionado no tiene rol de repartidor.")
        if not courier.is_active:
            raise CourierUnavailableError("El repartidor está desactivado.")
        order.assign_courier(courier.id, courier.full_name, actor=actor.label)
        updated = self._repository.update(order)
        if self._cache is not None:
            self._cache.delete(tracking_cache_key(str(updated.tracking_code)))
        return updated
