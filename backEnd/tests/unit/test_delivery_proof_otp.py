"""Tests for digital signature and OTP proof-of-delivery certification (US-11)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.domain.entities.order import Address, Order, OrderStatus, Recipient
from app.domain.exceptions import InvalidDeliveryProofError, OTPExpiredError
from app.domain.value_objects.tenant_id import TenantId
from app.main import create_app


def _client() -> TestClient:
    return TestClient(create_app(settings=Settings(app_env="test")))


def _create_in_transit_order(client: TestClient, headers: dict[str, str]) -> dict[str, object]:
    order = client.post(
        "/api/v1/orders",
        json={
            "recipient_name": "Sofía Ramírez",
            "recipient_phone": "3124445566",
            "street": "Carrera 100 # 15-80",
            "city": "Cali",
            "neighborhood": "Ciudad Jardín",
            "package_description": "Auriculares inalámbricos",
            "weight_kg": 0.4,
        },
        headers=headers,
    ).json()
    client.patch(
        f"/api/v1/orders/{order['id']}/status",
        json={"status": "IN_TRANSIT"},
        headers=headers,
    )
    return order


def test_deliver_order_with_digital_signature_and_reject_empty_signature() -> None:
    client = _client()
    headers = {"X-Tenant-ID": "tech-cali-01"}
    order = _create_in_transit_order(client, headers)

    empty_sig = client.post(
        f"/api/v1/orders/{order['id']}/deliver",
        json={"signature_data": "short"},
        headers=headers,
    )
    assert empty_sig.status_code == 400

    valid_sig = client.post(
        f"/api/v1/orders/{order['id']}/deliver",
        json={
            "signature_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwC",
            "courier_id": "courier-juan",
        },
        headers=headers,
    )
    assert valid_sig.status_code == 200
    body = valid_sig.json()
    assert body["status"] == "DELIVERED"
    assert body["delivery_proof"]["method"] == "SIGNATURE"
    assert body["delivery_proof"]["has_signature"] is True


def test_deliver_order_with_otp_validates_code_and_invalidates_tracking_cache() -> None:
    client = _client()
    headers = {"X-Tenant-ID": "moda-cali-02"}
    order = _create_in_transit_order(client, headers)
    code = order["tracking_code"]

    # Prime public tracking cache
    primed = client.get(f"/api/v1/public/track/{code}")
    assert primed.status_code == 200
    assert primed.json()["status"] == "IN_TRANSIT"

    otp_res = client.post(f"/api/v1/orders/{order['id']}/otp", headers=headers)
    assert otp_res.status_code == 200
    otp_code = otp_res.json()["otp_code"]
    assert len(otp_code) == 4 and otp_code.isdigit()

    wrong_otp = "0000" if otp_code != "0000" else "9999"
    bad_res = client.post(
        f"/api/v1/orders/{order['id']}/deliver",
        json={"otp_code": wrong_otp},
        headers=headers,
    )
    assert bad_res.status_code == 400

    ok_res = client.post(
        f"/api/v1/orders/{order['id']}/deliver",
        json={"otp_code": otp_code},
        headers=headers,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "DELIVERED"
    assert ok_res.json()["delivery_proof"]["method"] == "OTP"

    # Tracking cache must have been invalidated immediately
    refreshed = client.get(f"/api/v1/public/track/{code}")
    assert refreshed.status_code == 200
    assert refreshed.headers["X-Cache"] == "MISS"
    assert refreshed.json()["status"] == "DELIVERED"


def test_expired_otp_raises_domain_error() -> None:
    order = Order(
        tenant_id=TenantId("tienda-otp"),
        recipient=Recipient(full_name="Pedro Ruiz", phone="3009998877"),
        address=Address(street="Calle 70 # 1N-20", city="Cali"),
        package_description="Camisa de algodón",
    )
    order.transition_to(OrderStatus.IN_TRANSIT)
    otp = order.issue_delivery_otp(ttl_minutes=5)

    with pytest.raises(OTPExpiredError):
        order.complete_delivery_with_otp(
            str(otp),
            courier_id="courier-1",
            now=datetime.now(UTC) + timedelta(minutes=10),
        )

    with pytest.raises(InvalidDeliveryProofError):
        order.complete_delivery_with_otp("9999" if str(otp) != "9999" else "0000", "courier-1")
