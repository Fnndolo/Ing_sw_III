"""FastAPI HTTP router for tenant-scoped orders, QR waybills, and delivery proofs."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from app.adapters.api.auth_router import extract_bearer_context, resolve_tenant_id
from app.application.use_cases.deliver_order import (
    DeliverOrderCommand,
    DeliverOrderUseCase,
    IssueDeliveryOTPUseCase,
)
from app.application.use_cases.generate_waybill import GenerateWaybillUseCase
from app.application.use_cases.manage_orders import (
    CreateOrderCommand,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
    UpdateOrderStatusUseCase,
)
from app.domain.entities.order import DeliveryMethod, Order, OrderStatus
from app.domain.exceptions import (
    InvalidDeliveryProofError,
    InvalidStateTransitionError,
    OrderNotFoundError,
    OTPExpiredError,
    UnknownTenantError,
)
from app.ports.output.token_service import TokenServicePort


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
    verified_at: datetime
    has_signature: bool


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
    delivery_proof: DeliveryProofResponse | None = None

    @classmethod
    def from_domain(cls, order: Order) -> "OrderResponse":
        proof = None
        if order.delivery_proof is not None:
            proof = DeliveryProofResponse(
                method=order.delivery_proof.method,
                courier_id=order.delivery_proof.courier_id,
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
            delivery_proof=proof,
        )


class WaybillResponse(BaseModel):
    order_id: str
    tenant_id: str
    tracking_code: str
    tracking_url: str
    recipient_name: str
    recipient_phone: str
    delivery_address: str
    package_description: str
    weight_kg: float
    qr_svg: str
    qr_data_uri: str


OptionalTenantHeader = Annotated[str | None, Header(alias="X-Tenant-ID")]
OptionalAuthHeader = Annotated[str | None, Header(alias="Authorization")]


def build_orders_router(
    create_uc: CreateOrderUseCase,
    list_uc: ListOrdersUseCase,
    get_uc: GetOrderUseCase,
    update_status_uc: UpdateOrderStatusUseCase,
    waybill_uc: GenerateWaybillUseCase,
    issue_otp_uc: IssueDeliveryOTPUseCase,
    deliver_uc: DeliverOrderUseCase,
    token_service: TokenServicePort,
) -> APIRouter:
    """Create FastAPI router for DropFlow order management, QR waybills, and delivery proofs."""
    router = APIRouter(prefix="/api/v1/orders", tags=["Orders"])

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
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        try:
            order = create_uc.execute(
                CreateOrderCommand(
                    tenant_id=tenant_id,
                    recipient_name=payload.recipient_name,
                    recipient_phone=payload.recipient_phone,
                    recipient_email=payload.recipient_email,
                    street=payload.street,
                    city=payload.city,
                    neighborhood=payload.neighborhood,
                    reference=payload.reference,
                    package_description=payload.package_description,
                    weight_kg=payload.weight_kg,
                )
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except UnknownTenantError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        return OrderResponse.from_domain(order)

    @router.get(
        "",
        response_model=list[OrderResponse],
        summary="List delivery orders for the active tenant",
    )
    def list_orders(
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
        order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[OrderResponse]:
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        try:
            orders = list_uc.execute(
                tenant_id=tenant_id,
                status=order_status,
                limit=limit,
                offset=offset,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        return [OrderResponse.from_domain(o) for o in orders]

    @router.get(
        "/{order_id}",
        response_model=OrderResponse,
        summary="Get a single order belonging to the active tenant",
    )
    def get_order(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> OrderResponse:
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        try:
            order = get_uc.execute(tenant_id=tenant_id, order_id=order_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        return OrderResponse.from_domain(order)

    @router.patch(
        "/{order_id}/status",
        response_model=OrderResponse,
        summary="Transition order delivery status",
    )
    def update_order_status(
        order_id: str,
        payload: UpdateOrderStatusRequest,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> OrderResponse:
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        try:
            order = update_status_uc.execute(
                tenant_id=tenant_id,
                order_id=order_id,
                target_status=payload.status,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except InvalidStateTransitionError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        return OrderResponse.from_domain(order)

    @router.post(
        "/{order_id}/otp",
        response_model=IssuedOTPResponse,
        summary="Generate a 4-digit delivery verification OTP",
    )
    def issue_delivery_otp(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> IssuedOTPResponse:
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        try:
            issued = issue_otp_uc.execute(tenant_id=tenant_id, order_id=order_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except InvalidStateTransitionError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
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
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        auth_ctx = extract_bearer_context(authorization, token_service)
        courier_id = auth_ctx.subject if auth_ctx else (payload.courier_id or "courier-field")
        try:
            order = deliver_uc.execute(
                DeliverOrderCommand(
                    tenant_id=tenant_id,
                    order_id=order_id,
                    courier_id=courier_id,
                    signature_data=payload.signature_data,
                    otp_code=payload.otp_code,
                )
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except InvalidStateTransitionError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        except (OTPExpiredError, InvalidDeliveryProofError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        return OrderResponse.from_domain(order)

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
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        try:
            waybill = waybill_uc.execute(tenant_id=tenant_id, order_id=order_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        return WaybillResponse(
            order_id=waybill.order_id,
            tenant_id=waybill.tenant_id,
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

    @router.get(
        "/{order_id}/waybill/qr.svg",
        summary="Download raw SVG QR code for thermal label printing",
    )
    def get_waybill_qr_svg(
        order_id: str,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> Response:
        tenant_id = resolve_tenant_id(x_tenant_id, authorization, token_service)
        try:
            waybill = waybill_uc.execute(tenant_id=tenant_id, order_id=order_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        return Response(content=waybill.qr_svg, media_type="image/svg+xml")

    return router
