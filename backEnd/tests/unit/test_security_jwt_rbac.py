"""Security tests for JWT Tenant-Isolation, anti-tampering, and RBAC (US-12)."""

import base64
import json

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _client() -> TestClient:
    return TestClient(create_app(settings=Settings(app_env="test")))


def test_jwt_issues_and_enforces_tenant_isolation_and_anti_tampering() -> None:
    client = _client()

    token_res = client.post(
        "/api/v1/auth/token",
        json={"username": "laura.po", "tenant_id": "tienda-alfa", "role": "ADMIN"},
    )
    assert token_res.status_code == 200
    token = token_res.json()["access_token"]

    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["tenant_id"] == "tienda-alfa"
    assert me_res.json()["role"] == "ADMIN"

    # Tamper payload tenant_id without re-signing -> must return 401
    header_b64, payload_b64, sig_b64 = token.split(".")
    padded = payload_b64 + "=" * (-len(payload_b64) % 4)
    decoded_payload = json.loads(base64.urlsafe_b64decode(padded))
    decoded_payload["tenant_id"] = "tienda-victima"
    tampered_payload = (
        base64.urlsafe_b64encode(json.dumps(decoded_payload).encode()).decode().rstrip("=")
    )
    tampered_token = f"{header_b64}.{tampered_payload}.{sig_b64}"

    tampered_res = client.get(
        "/api/v1/orders",
        headers={"Authorization": f"Bearer {tampered_token}"},
    )
    assert tampered_res.status_code == 401

    # Mismatched X-Tenant-ID against valid JWT -> must return 403
    mismatch_res = client.get(
        "/api/v1/orders",
        headers={"Authorization": f"Bearer {token}", "X-Tenant-ID": "otra-tienda"},
    )
    assert mismatch_res.status_code == 403


def test_rbac_blocks_courier_from_admin_billing_endpoint() -> None:
    client = _client()

    courier_token = client.post(
        "/api/v1/auth/token",
        json={"username": "repartidor.01", "tenant_id": "tienda-alfa", "role": "COURIER"},
    ).json()["access_token"]

    admin_token = client.post(
        "/api/v1/auth/token",
        json={"username": "admin.01", "tenant_id": "tienda-alfa", "role": "ADMIN"},
    ).json()["access_token"]

    forbidden = client.get(
        "/api/v1/admin/billing-summary",
        headers={"Authorization": f"Bearer {courier_token}"},
    )
    assert forbidden.status_code == 403

    allowed = client.get(
        "/api/v1/admin/billing-summary",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["tenant_id"] == "tienda-alfa"
