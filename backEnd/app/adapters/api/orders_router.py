"""FastAPI HTTP router for tenant-scoped orders, QR waybills, and delivery proofs."""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated, TypeVar

from fastapi import APIRouter, Header, Query, Response, status
from pydantic import BaseModel, Field

from app.adapters.api.auth_router import resolve_actor
from app.adapters.api.errors import HANDLED_ERRORS, to_http_error
from app.application.actor import Actor
from app.application.use_cases.deliver_order import (
    DeliverOrderCommand,
    DeliverOrderUseCase,
    GetDeliveryProofUseCase,
    IssueDeliveryOTPUseCase,
)
from app.application.use_cases.generate_waybill import GenerateWaybillUseCase, Waybill
from app.application.use_cases.manage_orders import (
    AssignCourierUseCase,
    CreateOrderCommand,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
    UpdateOrderStatusUseCase,
)
from app.application.use_cases.manage_users import UserDirectory
from app.domain.entities.order import DeliveryMethod, Order, OrderEventType, OrderStatus
from app.ports.output.token_service import TokenServicePort

T = TypeVar("T")


class CreateOrderRequest(BaseModel):
    recipient_name: str = Field(..., min_length=2, max_length=120)
    recipient_phone: str = Field(..., min_length=7, max_length=30)
    recipient_email: str | None = Field(default=None, max_length=120)
    street: str = Field(..., min_length=5, max_length=200)
    city: str = Field(..., min_length=2, max_length=80)
    neighborhood: str = Field(default="", max_length=80)
    reference: str = Field(default="", max_length=200)
    package_description: str = Field(..., min_length=3, max_length=250)
    weight_kg: float = Field(default=1.0, gt=0, le=100)


class UpdateOrderStatusRequest(BaseModel):
    status: OrderStatus
    note: str = Field(default="", max_length=300)


class AssignCourierRequest(BaseModel):
    courier_id: str = Field(..., min_length=1, max_length=36)


class DeliverOrderRequest(BaseModel):
    signature_data: str | None = None
    otp_code: str | None = Field(default=None, min_length=4, max_length=4)
    courier_id: str | None = Field(default=None, max_length=80)


class IssuedOTPResponse(BaseModel):
    order_id: str
    tracking_code: str
    otp_code: str
    expires_at: datetime


class DeliveryProofResponse(BaseModel):
    method: DeliveryMethod
    courier_id: str
    courier_name: str | None = None
    verified_at: datetime
    has_signature: bool


class DeliveryProofDetailResponse(BaseModel):
    method: DeliveryMethod
    courier_id: str
    courier_name: str | None
    verified_at: datetime
    signature_data: str | None


class OrderEventResponse(BaseModel):
    id: str
    event_type: OrderEventType
    occurred_at: datetime
    actor: str | None
    detail: str


class OrderResponse(BaseModel):
    id: str
    tenant_id: str
    tracking_code: str
    status: OrderStatus
    recipient_name: str
    recipient_phone: str
    recipient_email: str | None
    street: str
    city: str
    neighborhood: str
    reference: str
    package_description: str
    weight_kg: float
    created_at: datetime
    updated_at: datetime
    assigned_courier_id: str | None = None
    assigned_courier_name: str | None = None
    delivery_proof: DeliveryProofResponse | None = None
    events: list[OrderEventResponse] = Field(default_factory=list)

    @classmethod
    def from_domain(cls, order: Order, names: dict[str, str] | None = None) -> "OrderResponse":
        names = names or {}
        proof = None
        if order.delivery_proof is not None:
            proof = DeliveryProofResponse(
                method=order.delivery_proof.method,
                courier_id=order.delivery_proof.courier_id,
                courier_name=names.get(order.delivery_proof.courier_id),
                verified_at=order.delivery_proof.verified_at,
                has_signature=bool(order.delivery_proof.signature_data),
            )
        return cls(
            id=order.id,
            tenant_id=str(order.tenant_id),
            tracking_code=str(order.tracking_code),
            status=order.status,
            recipient_name=order.recipient.full_name,
            recipient_phone=order.recipient.phone,
            recipient_email=order.recipient.email,
            street=order.address.street,
            city=order.address.city,
            neighborhood=order.address.neighborhood,
            reference=order.address.reference,
            package_description=order.package_description,
            weight_kg=order.weight_kg,
            created_at=order.created_at,
            updated_at=order.updated_at,
            assigned_courier_id=order.assigned_courier_id,
            assigned_courier_name=(
                names.get(order.assigned_courier_id) if order.assigned_courier_id else None
            ),
            delivery_proof=proof,
            events=[
                OrderEventResponse(
                    id=event.id,
                    event_type=event.event_type,
                    occurred_at=event.occurred_at,
                    actor=event.actor,
                    detail=event.detail,
                )
                for event in sorted(order.events, key=lambda e: e.occurred_at)
            ],
        )


class WaybillResponse(BaseModel):
    order_id: str
    tenant_id: str
    business_name: str
    tracking_code: str
    tracking_url: str
    recipient_name: str
    recipient_phone: str
    delivery_address: str
    package_description: str
    weight_kg: float
    qr_svg: str
    qr_data_uri: str

    @classmethod
    def from_waybill(cls, waybill: Waybill) -> "WaybillResponse":
        return cls(
            order_id=waybill.order_id,
            tenant_id=waybill.tenant_id,
            business_name=waybill.business_name,
            tracking_code=waybill.tracking_code,
            tracking_url=waybill.tracking_url,
            recipient_name=waybill.recipient_name,
            recipient_phone=waybill.recipient_phone,
            delivery_address=waybill.delivery_address,
            package_description=waybill.package_description,
            weight_kg=waybill.weight_kg,
            qr_svg=waybill.qr_svg,
            qr_data_uri=waybill.qr_data_uri,
        )


OptionalTenantHeader = Annotated[str | None, Header(alias="X-Tenant-ID")]
OptionalAuthHeader = Annotated[str | None, Header(alias="Authorization")]


def _run(action: Callable[[], T]) -> T:
    try:
        return action()
    except HANDLED_ERRORS as exc:
        raise to_http_error(exc) from exc


def build_orders_router(
    create_uc: CreateOrderUseCase,
    list_uc: ListOrdersUseCase,
    get_uc: GetOrderUseCase,
    update_status_uc: UpdateOrderStatusUseCase,
    waybill_uc: GenerateWaybillUseCase,
    issue_otp_uc: IssueDeliveryOTPUseCase,
    deliver_uc: DeliverOrderUseCase,
    token_service: TokenServicePort,
    assign_uc: AssignCourierUseCase,
    proof_uc: GetDeliveryProofUseCase,
    directory: UserDirectory,
    allow_tenant_header: bool = True,
) -> APIRouter:
    """Create FastAPI router for DropFlow order management, QR waybills, and delivery proofs."""
    router = APIRouter(prefix="/api/v1/orders", tags=["Orders"])

    def actor_for(x_tenant_id: str | None, authorization: str | None) -> Actor:
        return resolve_actor(x_tenant_id, authorization, token_service, allow_tenant_header)

    def present(order: Order, actor: Actor) -> OrderResponse:
        return OrderResponse.from_domain(order, _run(lambda: directory.names(actor.tenant_id)))

    @router.post(
        "",
        response_model=OrderResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Create a tenant-scoped delivery order",
    )
    def create_order(
        payload: CreateOrderRequest,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> OrderResponse:
        actor = actor_for(x_tenant_id, authorization)
        order = _run(
            lambda: create_uc.execute(
                CreateOrderCommand(
                    tenant_id=actor.tenant_id,
                    recipient_name=payload.recipient_name,
                    recipient_phone=payload.recipient_phone,
                    recipient_email=payload.recipient_email,
                    street=payload.street,
                    city=payload.city,
                    neighborhood=payload.neighborhood,
                    reference=payload.reference,
                    package_description=payload.package_description,
                    weight_kg=payload.weight_kg,
                    actor=actor.label,
                )
            )
        )
        return present(order, actor)

    @router.get(
        "",
        response_model=list[OrderResponse],
        summary="List (search, filter, paginate) orders; X-Total-Count has the full count",
    )
    def list_orders(
        response: Response,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
        order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
        q: Annotated[str | None, Query(max_length=80)] = None,
        courier_id: Annotated[str | None, Query(max_length=36)] = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[OrderResponse]:
        actor = actor_for(x_tenant_id, authorization)
        page = _run(
            lambda: list_uc.execute(
                actor,
                status=order_status,
                limit=limit,
                offset=offset,
                search=q,
                courier_id=courier_id,
            )
        )
        response.headers["X-Total-Count"] = str(page.total)
        names = _run(lambda: directory.names(actor.tenant_id))
        return [OrderResponse.from_domain(order, names) for order in page.items]

    @router.get(
        "/{order_id}",
        response_model=OrderResponse,
        summary="Get one order (with its event timeline)",
    )
    def get_order(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> OrderResponse:
        actor = actor_for(x_tenant_id, authorization)
        return present(_run(lambda: get_uc.execute(actor, order_id)), actor)

    @router.patch(
        "/{order_id}/status",
        response_model=OrderResponse,
        summary="Transition order delivery status (optional note, e.g. cancel reason)",
    )
    def update_order_status(
        order_id: str,
        payload: UpdateOrderStatusRequest,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> OrderResponse:
        actor = actor_for(x_tenant_id, authorization)
        order = _run(
            lambda: update_status_uc.execute(actor, order_id, payload.status, payload.note)
        )
        return present(order, actor)

    @router.post(
        "/{order_id}/assign",
        response_model=OrderResponse,
        summary="Assign (or re-assign) an open order to an active courier (ADMIN)",
    )
    def assign_courier(
        order_id: str,
        payload: AssignCourierRequest,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> OrderResponse:
        actor = actor_for(x_tenant_id, authorization)
        order = _run(lambda: assign_uc.execute(actor, order_id, payload.courier_id))
        return present(order, actor)

    @router.post(
        "/{order_id}/otp",
        response_model=IssuedOTPResponse,
        summary="Generate a 4-digit delivery verification OTP (merchant only)",
    )
    def issue_delivery_otp(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> IssuedOTPResponse:
        actor = actor_for(x_tenant_id, authorization)
        issued = _run(lambda: issue_otp_uc.execute(actor, order_id))
        return IssuedOTPResponse(
            order_id=issued.order_id,
            tracking_code=issued.tracking_code,
            otp_code=issued.otp_code,
            expires_at=issued.expires_at,
        )

    @router.post(
        "/{order_id}/deliver",
        response_model=OrderResponse,
        summary="Certify delivery with customer digital signature or OTP",
    )
    def deliver_order(
        order_id: str,
        payload: DeliverOrderRequest,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> OrderResponse:
        actor = actor_for(x_tenant_id, authorization)
        courier_id = actor.user_id or payload.courier_id or "courier-field"
        order = _run(
            lambda: deliver_uc.execute(
                DeliverOrderCommand(
                    actor=actor,
                    order_id=order_id,
                    courier_id=courier_id,
                    signature_data=payload.signature_data,
                    otp_code=payload.otp_code,
                )
            )
        )
        return present(order, actor)

    @router.get(
        "/{order_id}/proof",
        response_model=DeliveryProofDetailResponse,
        summary="Delivery proof with the signature image (merchant only)",
    )
    def get_delivery_proof(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> DeliveryProofDetailResponse:
        actor = actor_for(x_tenant_id, authorization)
        proof = _run(lambda: proof_uc.execute(actor, order_id))
        return DeliveryProofDetailResponse(
            method=proof.method,
            courier_id=proof.courier_id,
            courier_name=proof.courier_name,
            verified_at=proof.verified_at,
            signature_data=proof.signature_data,
        )

    @router.get(
        "/{order_id}/waybill",
        response_model=WaybillResponse,
        summary="Generate digital waybill with dynamic QR code",
    )
    def get_waybill(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> WaybillResponse:
        actor = actor_for(x_tenant_id, authorization)
        return WaybillResponse.from_waybill(_run(lambda: waybill_uc.execute(actor, order_id)))

    @router.get(
        "/{order_id}/waybill/qr.svg",
        summary="Download raw SVG QR code for thermal label printing",
    )
    def get_waybill_qr_svg(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> Response:
        actor = actor_for(x_tenant_id, authorization)
        waybill = _run(lambda: waybill_uc.execute(actor, order_id))
        return Response(content=waybill.qr_svg, media_type="image/svg+xml")

    return router
