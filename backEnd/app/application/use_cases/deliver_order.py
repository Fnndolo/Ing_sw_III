"""Use cases for issuing delivery OTPs and certifying deliveries (US-11)."""

from dataclasses import dataclass
from datetime import datetime

from app.domain.entities.order import Order
from app.domain.exceptions import InvalidDeliveryProofError, OrderNotFoundError
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort


@dataclass(frozen=True, slots=True)
class IssuedOTPResult:
    order_id: str
    tracking_code: str
    otp_code: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class DeliverOrderCommand:
    tenant_id: str
    order_id: str
    courier_id: str
    signature_data: str | None = None
    otp_code: str | None = None


class IssueDeliveryOTPUseCase:
    """Issue a temporary 4-digit delivery verification OTP for an order."""

    def __init__(self, repository: OrderRepositoryPort) -> None:
        self._repository = repository

    def execute(self, tenant_id: str, order_id: str, ttl_minutes: int = 30) -> IssuedOTPResult:
        order = self._repository.get_by_id(TenantId(tenant_id), order_id)
        if order is None:
            raise OrderNotFoundError(f"Order '{order_id}' not found for tenant '{tenant_id}'.")

        otp = order.issue_delivery_otp(ttl_minutes=ttl_minutes)
        updated = self._repository.update(order)
        assert updated.otp_expires_at is not None
        return IssuedOTPResult(
            order_id=updated.id,
            tracking_code=str(updated.tracking_code),
            otp_code=str(otp),
            expires_at=updated.otp_expires_at,
        )


class DeliverOrderUseCase:
    """Certify final delivery via digital signature or OTP and invalidate public cache."""

    def __init__(
        self,
        repository: OrderRepositoryPort,
        cache: CachePort | None = None,
    ) -> None:
        self._repository = repository
        self._cache = cache

    def execute(self, cmd: DeliverOrderCommand) -> Order:
        order = self._repository.get_by_id(TenantId(cmd.tenant_id), cmd.order_id)
        if order is None:
            raise OrderNotFoundError(
                f"Order '{cmd.order_id}' not found for tenant '{cmd.tenant_id}'."
            )

        if cmd.signature_data is not None:
            order.complete_delivery_with_signature(cmd.signature_data, cmd.courier_id)
        elif cmd.otp_code is not None:
            order.complete_delivery_with_otp(cmd.otp_code, cmd.courier_id)
        else:
            raise InvalidDeliveryProofError(
                "Delivery requires either 'signature_data' or 'otp_code'."
            )

        updated = self._repository.update(order)
        if self._cache is not None:
            self._cache.delete(f"track:{updated.tracking_code}")
        return updated
