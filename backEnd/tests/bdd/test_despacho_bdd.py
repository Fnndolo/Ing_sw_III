"""Executable Gherkin BDD acceptance steps for DropFlow (US-13)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from app.config import Settings
from app.main import create_app

scenarios("features/despacho_completo.feature")


@pytest.fixture
def ctx() -> dict[str, Any]:
    return {
        "client": TestClient(create_app(settings=Settings(app_env="test"))),
    }


def _issue_headers(client: TestClient, tenant_id: str, role: str) -> dict[str, str]:
    token = client.post(
        "/api/v1/auth/token",
        json={"username": f"user.{role.lower()}", "tenant_id": tenant_id, "role": role},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@given(parsers.parse('que el comercio "{tenant_id}" tiene un token JWT con rol "{role}"'))
def tenant_with_jwt(ctx: dict[str, Any], tenant_id: str, role: str) -> None:
    ctx["tenant_id"] = tenant_id
    ctx["headers"] = _issue_headers(ctx["client"], tenant_id, role)


@given(parsers.parse('que el comercio "{tenant_id}" tiene un pedido en estado "IN_TRANSIT"'))
def tenant_with_in_transit_order(ctx: dict[str, Any], tenant_id: str) -> None:
    client: TestClient = ctx["client"]
    headers = _issue_headers(client, tenant_id, "ADMIN")
    order = client.post(
        "/api/v1/orders",
        json={
            "recipient_name": "Cliente BDD",
            "recipient_phone": "3151234567",
            "street": "Avenida Pasoancho # 40-10",
            "city": "Cali",
            "neighborhood": "El Limonar",
            "package_description": "Pedido prueba BDD",
            "weight_kg": 1.3,
        },
        headers=headers,
    ).json()
    client.patch(
        f"/api/v1/orders/{order['id']}/status",
        json={"status": "IN_TRANSIT"},
        headers=headers,
    )
    ctx["tenant_id"] = tenant_id
    ctx["headers"] = headers
    ctx["order"] = order


@given("el comercio emite un código OTP de verificación para ese pedido")
def issue_otp_for_order(ctx: dict[str, Any]) -> None:
    client: TestClient = ctx["client"]
    order_id = ctx["order"]["id"]
    otp_res = client.post(f"/api/v1/orders/{order_id}/otp", headers=ctx["headers"])
    assert otp_res.status_code == 200
    ctx["otp_code"] = otp_res.json()["otp_code"]


@when(parsers.parse('registra un pedido para "{recipient}" en "{street}"'))
def register_order(ctx: dict[str, Any], recipient: str, street: str) -> None:
    client: TestClient = ctx["client"]
    res = client.post(
        "/api/v1/orders",
        json={
            "recipient_name": recipient,
            "recipient_phone": "3108887766",
            "street": street,
            "city": "Cali",
            "neighborhood": "Granada",
            "package_description": "Paquete comercial",
            "weight_kg": 2.0,
        },
        headers=ctx["headers"],
    )
    ctx["response"] = res
    ctx["order"] = res.json()


@when("el repartidor certifica la entrega enviando el código OTP correcto")
def deliver_with_valid_otp(ctx: dict[str, Any]) -> None:
    client: TestClient = ctx["client"]
    courier_headers = _issue_headers(client, ctx["tenant_id"], "COURIER")
    res = client.post(
        f"/api/v1/orders/{ctx['order']['id']}/deliver",
        json={"otp_code": ctx["otp_code"]},
        headers=courier_headers,
    )
    ctx["response"] = res


@when("el repartidor intenta certificar la entrega con un OTP inválido")
def deliver_with_invalid_otp(ctx: dict[str, Any]) -> None:
    client: TestClient = ctx["client"]
    courier_headers = _issue_headers(client, ctx["tenant_id"], "COURIER")
    wrong = "0000" if ctx["otp_code"] != "0000" else "9999"
    res = client.post(
        f"/api/v1/orders/{ctx['order']['id']}/deliver",
        json={"otp_code": wrong},
        headers=courier_headers,
    )
    ctx["response"] = res


@when("el usuario consulta el resumen de facturación del comercio")
def query_billing_summary(ctx: dict[str, Any]) -> None:
    client: TestClient = ctx["client"]
    ctx["response"] = client.get("/api/v1/admin/billing-summary", headers=ctx["headers"])


@then(
    parsers.parse('el pedido se crea con estado "{expected_status}" y un código de rastreo único')
)
def verify_order_created(ctx: dict[str, Any], expected_status: str) -> None:
    assert ctx["response"].status_code == 201
    assert ctx["order"]["status"] == expected_status
    assert ctx["order"]["tracking_code"].startswith("DF-")


@then("al solicitar su guía digital obtiene un código QR SVG válido")
def verify_qr_waybill(ctx: dict[str, Any]) -> None:
    client: TestClient = ctx["client"]
    res = client.get(f"/api/v1/orders/{ctx['order']['id']}/waybill", headers=ctx["headers"])
    assert res.status_code == 200
    assert "<svg" in res.json()["qr_svg"]


@then(
    parsers.parse(
        'el pedido cambia a estado "{expected_status}" con método de prueba "{expected_method}"'
    )
)
def verify_delivered_order(
    ctx: dict[str, Any],
    expected_status: str,
    expected_method: str,
) -> None:
    assert ctx["response"].status_code == 200
    body = ctx["response"].json()
    assert body["status"] == expected_status
    assert body["delivery_proof"]["method"] == expected_method


@then(parsers.parse('el cliente final consulta el tracking público y observa el estado "{state}"'))
def verify_public_tracking_state(ctx: dict[str, Any], state: str) -> None:
    client: TestClient = ctx["client"]
    code = ctx["order"]["tracking_code"]
    res = client.get(f"/api/v1/public/track/{code}")
    assert res.status_code == 200
    assert res.json()["status"] == state


@then(parsers.parse("la plataforma rechaza la operación con estado HTTP {status_code:d}"))
def verify_http_rejection(ctx: dict[str, Any], status_code: int) -> None:
    assert ctx["response"].status_code == status_code
