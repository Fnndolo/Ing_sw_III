"""Use case for generating printable digital waybills with dynamic QR codes."""

from dataclasses import dataclass

from app.domain.exceptions import OrderNotFoundError
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.order_repository import OrderRepositoryPort
from app.ports.output.qr_generator import QRGeneratorPort


@dataclass(frozen=True, slots=True)
class Waybill:
    """Digital shipping label containing QR tracking metadata."""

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


class GenerateWaybillUseCase:
    """Build a digital waybill and QR code bound to the public tracking URL."""

    def __init__(
        self,
        repository: OrderRepositoryPort,
        qr_generator: QRGeneratorPort,
        public_tracking_base_url: str,
    ) -> None:
        self._repository = repository
        self._qr_generator = qr_generator
        self._base_url = public_tracking_base_url.rstrip("/")

    def execute(self, tenant_id: str, order_id: str) -> Waybill:
        order = self._repository.get_by_id(TenantId(tenant_id), order_id)
        if order is None:
            raise OrderNotFoundError(f"Order '{order_id}' not found for tenant '{tenant_id}'.")

        tracking_code = str(order.tracking_code)
        tracking_url = f"{self._base_url}/track/{tracking_code}"
        address_parts = [order.address.street, order.address.neighborhood, order.address.city]
        formatted_address = ", ".join(part for part in address_parts if part)

        return Waybill(
            order_id=order.id,
            tenant_id=str(order.tenant_id),
            tracking_code=tracking_code,
            tracking_url=tracking_url,
            recipient_name=order.recipient.full_name,
            recipient_phone=order.recipient.phone,
            delivery_address=formatted_address,
            package_description=order.package_description,
            weight_kg=order.weight_kg,
            qr_svg=self._qr_generator.generate_svg(tracking_url),
            qr_data_uri=self._qr_generator.generate_data_uri(tracking_url),
        )
