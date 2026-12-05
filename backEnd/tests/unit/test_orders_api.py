"""Integration tests for Orders REST API and QR Waybills (US-04 & US-05)."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _client() -> TestClient:
    return TestClient(create_app(settings=Settings(app_env="test")))


def _valid_order_payload() -> dict[str, object]:
    return {
        "recipient_name": "Carlos Herrera",
        "recipient_phone": "3159998877",
        "recipient_email": "carlos@example.com",
        "street": "Calle 9 # 42-15",
        "city": "Cali",
        "neighborhood": "El Ingenio",
        "reference": "Portería principal",
        "package_description": "Repuesto freno delantero",
        "weight_kg": 2.4,
    }


def test_create_list_get_and_transition_order() -> None:
    client = _client()
    headers = {"X-Tenant-ID": "repuestos-cali"}

    create_res = client.post("/api/v1/orders", json=_valid_order_payload(), headers=headers)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["status"] == "CREATED"
    assert created["tenant_id"] == "repuestos-cali"
    assert created["tracking_code"].startswith("DF-")

    list_res = client.get("/api/v1/orders", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    get_res = client.get(f"/api/v1/orders/{created['id']}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["tracking_code"] == created["tracking_code"]

    invalid_patch = client.patch(
        f"/api/v1/orders/{created['id']}/status",
        json={"status": "DELIVERED"},
        headers=headers,
    )
    assert invalid_patch.status_code == 409

    transit_patch = client.patch(
        f"/api/v1/orders/{created['id']}/status",
        json={"status": "IN_TRANSIT"},
        headers=headers,
    )
    assert transit_patch.status_code == 200
    assert transit_patch.json()["status"] == "IN_TRANSIT"


def test_create_order_rejects_invalid_payload_with_422() -> None:
    client = _client()
    res = client.post(
        "/api/v1/orders",
        json={"recipient_name": "", "street": "x"},
        headers={"X-Tenant-ID": "tienda-01"},
    )
    assert res.status_code == 422


def test_waybill_generates_dynamic_qr_pointing_to_public_tracking() -> None:
    client = _client()
    headers = {"X-Tenant-ID": "moda-sur-01"}

    created = client.post("/api/v1/orders", json=_valid_order_payload(), headers=headers).json()

    waybill_res = client.get(f"/api/v1/orders/{created['id']}/waybill", headers=headers)
    assert waybill_res.status_code == 200
    waybill = waybill_res.json()
    assert waybill["tracking_code"] == created["tracking_code"]
    assert waybill["tracking_url"].endswith(f"/track/{created['tracking_code']}")
    assert "<svg" in waybill["qr_svg"]
    assert waybill["qr_data_uri"].startswith("data:image/svg+xml")

    svg_res = client.get(f"/api/v1/orders/{created['id']}/waybill/qr.svg", headers=headers)
    assert svg_res.status_code == 200
    assert svg_res.headers["content-type"].startswith("image/svg+xml")
    assert "<svg" in svg_res.text


def test_domain_errors_reach_users_in_spanish() -> None:
    from app.adapters.api.errors import user_facing_detail

    assert user_facing_detail("Invalid delivery OTP code.") == (
        "El código OTP no es correcto. Verifícalo con el destinatario."
    )
    assert user_facing_detail("Cannot transition order from DELIVERED to CANCELLED.") == (
        "El pedido está entregado y no puede pasar a cancelado."
    )
    assert user_facing_detail("Tracking code 'DF-AAAAAAAA' not found.") == (
        "No encontramos un envío con esa guía."
    )
    # Messages without a translation pass through untouched.
    assert user_facing_detail("Tenant 'x' is not registered in DropFlow.") == (
        "Tenant 'x' is not registered in DropFlow."
    )
