"""Shared helpers for API tests of accounts, teams and orders."""

from typing import Any

from fastapi.testclient import TestClient

from app.adapters.cache.in_memory_cache_adapter import InMemoryCacheAdapter
from app.adapters.security.scrypt_password_hasher import ScryptPasswordHasher
from app.config import Settings
from app.main import create_app

PASSWORD = "Clave2026x"
FAST_HASHER = ScryptPasswordHasher(n=2**10)  # same algorithm, cheaper for tests

ORDER_PAYLOAD: dict[str, Any] = {
    "recipient_name": "Valentina Ospina",
    "recipient_phone": "3165550011",
    "street": "Carrera 100 # 16-20",
    "city": "Cali",
    "neighborhood": "Valle del Lili",
    "reference": "Torre 3, apto 501",
    "package_description": "Zapatillas de running",
    "weight_kg": 1.1,
}


def make_client(**overrides: Any) -> TestClient:
    settings = overrides.pop("settings", None) or Settings(app_env="test")
    overrides.setdefault("password_hasher", FAST_HASHER)
    overrides.setdefault("cache", InMemoryCacheAdapter())
    return TestClient(create_app(settings=settings, **overrides))


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(
    client: TestClient,
    tenant_id: str = "moda-cali",
    email: str = "duena@modacali.test",
    business_name: str = "Moda Cali",
    full_name: str = "Paula Cárdenas",
) -> dict[str, Any]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "business_name": business_name,
            "tenant_id": tenant_id,
            "full_name": full_name,
            "email": email,
            "password": PASSWORD,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def login(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return bearer(res.json()["access_token"])


def create_courier(
    client: TestClient,
    admin: dict[str, str],
    email: str,
    full_name: str = "Carlos Ríos",
) -> dict[str, Any]:
    res = client.post(
        "/api/v1/users",
        json={"full_name": full_name, "email": email, "password": PASSWORD, "phone": "3157781234"},
        headers=admin,
    )
    assert res.status_code == 201, res.text
    return res.json()


def create_order(client: TestClient, headers: dict[str, str], **fields: Any) -> dict[str, Any]:
    res = client.post("/api/v1/orders", json={**ORDER_PAYLOAD, **fields}, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def merchant_with_courier(client: TestClient) -> tuple[dict[str, str], dict[str, str], str]:
    """Register a merchant with one courier; returns (admin headers, courier headers, id)."""
    session = register(client)
    admin = bearer(session["access_token"])
    courier = create_courier(client, admin, "carlos@modacali.test")
    return admin, login(client, "carlos@modacali.test"), courier["id"]
