"""Who is performing a request, and the role rules shared by the use cases (US-12)."""

from dataclasses import dataclass

from app.domain.entities.auth import UserRole
from app.domain.entities.order import Order
from app.domain.exceptions import OrderNotFoundError, PermissionDeniedError

INTEGRATION_ACTOR_NAME = "Integración API"


@dataclass(frozen=True, slots=True)
class Actor:
    """Authenticated caller. `user_id` is None for legacy X-Tenant-ID integrations."""

    tenant_id: str
    role: UserRole
    user_id: str | None = None
    display_name: str = ""

    @classmethod
    def integration(cls, tenant_id: str) -> "Actor":
        """Legacy header-only caller (tests, K6): full merchant permissions, no user."""
        return cls(tenant_id=tenant_id, role=UserRole.ADMIN, display_name=INTEGRATION_ACTOR_NAME)

    @property
    def is_courier(self) -> bool:
        return self.role == UserRole.COURIER

    @property
    def label(self) -> str:
        """Name stored in the order timeline."""
        return self.display_name or self.user_id or INTEGRATION_ACTOR_NAME


def require_admin(actor: Actor) -> None:
    if actor.role != UserRole.ADMIN:
        raise PermissionDeniedError("Esta acción requiere el rol de administrador del comercio.")


def ensure_order_visible(order: Order, actor: Actor) -> None:
    """Couriers only reach their own orders or still-unassigned ones (404, not 403)."""
    if actor.is_courier and order.assigned_courier_id not in (None, actor.user_id):
        raise OrderNotFoundError(f"Order '{order.id}' not found for tenant '{actor.tenant_id}'.")
