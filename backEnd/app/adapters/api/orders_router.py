"""FastAPI HTTP router for tenant-scoped shipping orders (US-04 & US-05)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from app.application.use_cases.generate_waybill import GenerateWaybillUseCase
from app.application.use_cases.manage_orders import (
    CreateOrderCommand,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
    UpdateOrderStatusUseCase,
)
from app.domain.entities.order import Order, OrderStatus
from app.domain.exceptions import InvalidStateTransitionError, OrderNotFoundError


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

    @classmethod
    def from_domain(cls, order: Order) -> "OrderResponse":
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


TenantHeader = Annotated[str, Header(alias="X-Tenant-ID", min_length=3, max_length=50)]


def build_orders_router(
    create_uc: CreateOrderUseCase,
    list_uc: ListOrdersUseCase,
    get_uc: GetOrderUseCase,
    update_status_uc: UpdateOrderStatusUseCase,
    waybill_uc: GenerateWaybillUseCase,
) -> APIRouter:
    """Create FastAPI router for DropFlow order management and digital waybills."""
    router = APIRouter(prefix="/api/v1/orders", tags=["Orders"])

    @router.post(
        "",
        response_model=OrderResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Create a tenant-scoped delivery order",
    )
    def create_order(
        payload: CreateOrderRequest,
        x_tenant_id: TenantHeader,
    ) -> OrderResponse:
        try:
            order = create_uc.execute(
                CreateOrderCommand(
                    tenant_id=x_tenant_id,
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
        return OrderResponse.from_domain(order)

    @router.get(
        "",
        response_model=list[OrderResponse],
        summary="List delivery orders for the active tenant",
    )
    def list_orders(
        x_tenant_id: TenantHeader,
        order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[OrderResponse]:
        try:
            orders = list_uc.execute(
                tenant_id=x_tenant_id,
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
    def get_order(order_id: str, x_tenant_id: TenantHeader) -> OrderResponse:
        try:
            order = get_uc.execute(tenant_id=x_tenant_id, order_id=order_id)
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
        x_tenant_id: TenantHeader,
    ) -> OrderResponse:
        try:
            order = update_status_uc.execute(
                tenant_id=x_tenant_id,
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

    @router.get(
        "/{order_id}/waybill",
        response_model=WaybillResponse,
        summary="Generate digital waybill with dynamic QR code",
    )
    def get_waybill(order_id: str, x_tenant_id: TenantHeader) -> WaybillResponse:
        try:
            waybill = waybill_uc.execute(tenant_id=x_tenant_id, order_id=order_id)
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
    def get_waybill_qr_svg(order_id: str, x_tenant_id: TenantHeader) -> Response:
        try:
            waybill = waybill_uc.execute(tenant_id=x_tenant_id, order_id=order_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        return Response(content=waybill.qr_svg, media_type="image/svg+xml")

    return router
