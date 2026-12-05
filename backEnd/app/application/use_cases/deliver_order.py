"""Use cases for issuing delivery OTPs and certifying deliveries (US-11)."""

from dataclasses import dataclass
from datetime import datetime

from app.application.actor import Actor, require_admin
from app.application.use_cases.manage_orders import claim_if_unassigned, load_order
from app.application.use_cases.public_tracking import tracking_cache_key
from app.domain.entities.order import DeliveryMethod, Order
from app.domain.exceptions import (
    InvalidDeliveryProofError,
    OrderNotFoundError,
    PermissionDeniedError,
)
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort
from app.ports.output.user_repository import UserRepositoryPort


@dataclass(frozen=True, slots=True)
class IssuedOTPResult:
    order_id: str
    tracking_code: str
    otp_code: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class DeliverOrderCommand:
    actor: Actor
    order_id: str
    courier_id: str
    signature_data: str | None = None
    otp_code: str | None = None


class IssueDeliveryOTPUseCase:
    """Issue a temporary 4-digit OTP; the merchant hands it to the recipient."""

    def __init__(self, repository: OrderRepositoryPort) -> None:
        self._repository = repository

    def execute(self, actor: Actor, order_id: str, ttl_minutes: int = 30) -> IssuedOTPResult:
        if actor.is_courier:
            raise PermissionDeniedError(
                "El código OTP lo genera el comercio y lo entrega al destinatario."
            )
        order = load_order(self._repository, actor, order_id)
        otp = order.issue_delivery_otp(ttl_minutes=ttl_minutes, actor=actor.label)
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
        users: UserRepositoryPort | None = None,
    ) -> None:
        self._repository = repository
        self._cache = cache
        self._users = users

    def execute(self, cmd: DeliverOrderCommand) -> Order:
        order = load_order(self._repository, cmd.actor, cmd.order_id)
        claim_if_unassigned(order, cmd.actor, self._users)
        label = cmd.actor.display_name or cmd.courier_id

        if cmd.signature_data is not None:
            order.complete_delivery_with_signature(cmd.signature_data, cmd.courier_id, label)
        elif cmd.otp_code is not None:
            order.complete_delivery_with_otp(cmd.otp_code, cmd.courier_id, actor=label)
        else:
            raise InvalidDeliveryProofError(
                "Delivery requires either 'signature_data' or 'otp_code'."
            )

        updated = self._repository.update(order)
        if self._cache is not None:
            self._cache.delete(tracking_cache_key(str(updated.tracking_code)))
        return updated


@dataclass(frozen=True, slots=True)
class DeliveryProofView:
    method: DeliveryMethod
    courier_id: str
    courier_name: str | None
    verified_at: datetime
    signature_data: str | None


class GetDeliveryProofUseCase:
    """Return the certified proof (including the signature image) to the merchant."""

    def __init__(
        self,
        repository: OrderRepositoryPort,
        users: UserRepositoryPort | None = None,
    ) -> None:
        self._repository = repository
        self._users = users

    def execute(self, actor: Actor, order_id: str) -> DeliveryProofView:
        require_admin(actor)
        order = load_order(self._repository, actor, order_id)
        proof = order.delivery_proof
        if proof is None:
            raise OrderNotFoundError("Este pedido todavía no tiene prueba de entrega.")
        courier_name = None
        if self._users is not None:
            courier = self._users.get_by_id(order.tenant_id, proof.courier_id)
            courier_name = courier.full_name if courier is not None else None
        return DeliveryProofView(
            method=proof.method,
            courier_id=proof.courier_id,
            courier_name=courier_name,
            verified_at=proof.verified_at,
            signature_data=proof.signature_data,
        )
