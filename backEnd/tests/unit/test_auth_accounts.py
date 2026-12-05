"""Login, merchant sign-up, sessions and production hardening (US-12)."""

import pytest

from app.adapters.security.jwt_token_service import JWTTokenService
from app.adapters.security.scrypt_password_hasher import ScryptPasswordHasher
from app.config import Settings
from app.domain.entities.auth import AuthContext, UserRole
from app.domain.value_objects.tenant_id import TenantId
from tests.unit.support import (
    PASSWORD,
    bearer,
    create_courier,
    login,
    make_client,
    register,
)


def test_scrypt_hasher_salts_each_password_and_rejects_tampering() -> None:
    hasher = ScryptPasswordHasher(n=2**10)
    first, second = hasher.hash("Secreta123"), hasher.hash("Secreta123")
    assert first != second  # random salt per password
    assert first.startswith("scrypt$1024$8$1$")
    assert hasher.verify("Secreta123", first)
    assert not hasher.verify("secreta123", first)
    for broken in ("", "plain-text", "bcrypt$1$2$3$4$5", "scrypt$1024$8$1$!!$!!", first[:-4]):
        assert not hasher.verify("Secreta123", broken)


def test_register_creates_tenant_and_admin_session() -> None:
    client = make_client()
    session = register(client)

    assert session["token_type"] == "bearer"
    assert session["expires_in"] == 3600
    user = session["user"]
    assert user["role"] == "ADMIN"
    assert user["tenant_id"] == "moda-cali"
    assert user["business_name"] == "Moda Cali"
    assert "password_hash" not in user

    me = client.get("/api/v1/auth/me", headers=bearer(session["access_token"]))
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "duena@modacali.test"
    assert me.json()["user"]["business_name"] == "Moda Cali"


def test_register_rejects_duplicates_and_weak_input() -> None:
    client = make_client()
    register(client)

    taken_tenant = client.post(
        "/api/v1/auth/register",
        json={
            "business_name": "Otra Moda",
            "tenant_id": "moda-cali",
            "full_name": "Ana Gómez",
            "email": "ana@otra.test",
            "password": PASSWORD,
        },
    )
    assert taken_tenant.status_code == 409
    assert taken_tenant.json()["detail"] == "Ese identificador de comercio ya está en uso."

    taken_email = client.post(
        "/api/v1/auth/register",
        json={
            "business_name": "Otra Moda",
            "tenant_id": "otra-moda",
            "full_name": "Ana Gómez",
            "email": "DUENA@modacali.test",
            "password": PASSWORD,
        },
    )
    assert taken_email.status_code == 409
    assert taken_email.json()["detail"] == "Ese correo ya está registrado."

    weak = client.post(
        "/api/v1/auth/register",
        json={
            "business_name": "Otra Moda",
            "tenant_id": "otra-moda",
            "full_name": "Ana Gómez",
            "email": "ana@otra.test",
            "password": "solo-letras",
        },
    )
    assert weak.status_code == 422
    assert "letras y números" in weak.json()["detail"]

    bad_slug = client.post(
        "/api/v1/auth/register",
        json={
            "business_name": "Otra Moda",
            "tenant_id": "Otra Moda!",
            "full_name": "Ana Gómez",
            "email": "ana@otra.test",
            "password": PASSWORD,
        },
    )
    assert bad_slug.status_code == 422


def test_login_verifies_password_and_never_reveals_which_field_failed() -> None:
    client = make_client()
    register(client)

    assert login(client, "  Duena@ModaCali.test ")["Authorization"].startswith("Bearer ")
    for email, password in (("duena@modacali.test", "Incorrecta1"), ("nadie@x.test", PASSWORD)):
        res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert res.status_code == 401
        assert res.json()["detail"] == "Correo o contraseña incorrectos."


def test_deactivated_courier_cannot_log_in_and_loses_its_session() -> None:
    client = make_client()
    admin = bearer(register(client)["access_token"])
    courier = create_courier(client, admin, "carlos@modacali.test")
    courier_headers = login(client, "carlos@modacali.test")

    res = client.patch(f"/api/v1/users/{courier['id']}", json={"is_active": False}, headers=admin)
    assert res.status_code == 200
    assert res.json()["is_active"] is False

    denied = client.post(
        "/api/v1/auth/login", json={"email": "carlos@modacali.test", "password": PASSWORD}
    )
    assert denied.status_code == 403
    assert "desactivada" in denied.json()["detail"]
    assert client.get("/api/v1/auth/me", headers=courier_headers).status_code == 401


def test_me_requires_token_and_tolerates_tokens_without_account() -> None:
    client = make_client()
    assert client.get("/api/v1/auth/me").status_code == 401
    token = client.post(
        "/api/v1/auth/token",
        json={"username": "qa.bot", "tenant_id": "tienda-qa", "role": "ADMIN"},
    ).json()["access_token"]
    me = client.get("/api/v1/auth/me", headers=bearer(token))
    assert me.status_code == 200
    assert me.json()["user"] is None


def test_jwt_carries_display_name_claim() -> None:
    service = JWTTokenService(secret_key="x" * 32)
    token = service.issue_token(
        AuthContext(
            subject="user-1",
            tenant_id=TenantId("moda-cali"),
            role=UserRole.COURIER,
            display_name=" Carlos Ríos ",
        )
    )
    ctx = service.verify_token(token)
    assert ctx.display_name == "Carlos Ríos"
    assert ctx.role == UserRole.COURIER


@pytest.mark.parametrize("path", ["/api/v1/orders", "/api/v1/users", "/api/v1/dashboard/stats"])
def test_production_disables_header_only_access_and_passwordless_tokens(path: str) -> None:
    client = make_client(settings=Settings(app_env="production"))
    assert client.get(path, headers={"X-Tenant-ID": "moda-cali"}).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/token",
            json={"username": "qa.bot", "tenant_id": "moda-cali", "role": "ADMIN"},
        ).status_code
        == 404
    )

    admin = bearer(register(client)["access_token"])
    assert client.get(path, headers=admin).status_code == 200
