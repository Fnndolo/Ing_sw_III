"""Team management, courier assignment, role rules and order timeline (US-04/US-10/US-12)."""

from tests.unit.support import (
    bearer,
    create_courier,
    create_order,
    login,
    make_client,
    merchant_with_courier,
    register,
)

SIGNATURE = "data:image/png;base64," + "iVBORw0KGgo" * 10


def test_admin_manages_couriers_and_couriers_cannot_manage_the_team() -> None:
    client = make_client()
    admin, courier, courier_id = merchant_with_courier(client)
    create_courier(client, admin, "maria@modacali.test", full_name="María López")

    couriers = client.get("/api/v1/users?role=COURIER", headers=admin).json()
    assert [u["full_name"] for u in couriers] == ["Carlos Ríos", "María López"]
    assert len(client.get("/api/v1/users", headers=admin).json()) == 3

    updated = client.patch(
        f"/api/v1/users/{courier_id}",
        json={"full_name": "Carlos A. Ríos", "phone": ""},
        headers=admin,
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Carlos A. Ríos"
    assert updated.json()["phone"] is None

    duplicate = client.post(
        "/api/v1/users",
        json={"full_name": "Otro", "email": "CARLOS@modacali.test", "password": "Clave2026x"},
        headers=admin,
    )
    assert duplicate.status_code == 409

    assert client.get("/api/v1/users", headers=courier).status_code == 403
    assert (
        client.post(
            "/api/v1/users",
            json={"full_name": "Intruso", "email": "x@x.test", "password": "Clave2026x"},
            headers=courier,
        ).status_code
        == 403
    )
    assert client.get("/api/v1/users").status_code == 401


def test_admin_cannot_deactivate_itself_or_touch_other_tenants_users() -> None:
    client = make_client()
    session = register(client)
    admin = bearer(session["access_token"])
    me = session["user"]["id"]

    res = client.patch(f"/api/v1/users/{me}", json={"is_active": False}, headers=admin)
    assert res.status_code == 409
    assert res.json()["detail"] == "No puedes desactivar tu propia cuenta."

    other = bearer(register(client, tenant_id="otra-moda", email="otra@moda.test")["access_token"])
    assert (
        client.patch(f"/api/v1/users/{me}", json={"phone": "3001112233"}, headers=other).status_code
        == 404
    )


def test_assignment_rules_and_timeline() -> None:
    client = make_client()
    admin, courier, courier_id = merchant_with_courier(client)
    admin_id = client.get("/api/v1/auth/me", headers=admin).json()["user"]["id"]
    order = create_order(client, admin)
    assert [e["event_type"] for e in order["events"]] == ["CREATED"]
    assert order["events"][0]["actor"] == "Paula Cárdenas"

    assigned = client.post(
        f"/api/v1/orders/{order['id']}/assign", json={"courier_id": courier_id}, headers=admin
    )
    assert assigned.status_code == 200
    body = assigned.json()
    assert body["assigned_courier_id"] == courier_id
    assert body["assigned_courier_name"] == "Carlos Ríos"
    assert body["events"][-1]["event_type"] == "ASSIGNED"
    assert body["events"][-1]["detail"] == "Carlos Ríos"

    not_courier = client.post(
        f"/api/v1/orders/{order['id']}/assign", json={"courier_id": admin_id}, headers=admin
    )
    assert not_courier.status_code == 422
    missing = client.post(
        f"/api/v1/orders/{order['id']}/assign", json={"courier_id": "no-existe"}, headers=admin
    )
    assert missing.status_code == 404
    assert (
        client.post(
            f"/api/v1/orders/{order['id']}/assign",
            json={"courier_id": courier_id},
            headers=courier,
        ).status_code
        == 403
    )

    other = create_courier(client, admin, "inactivo@modacali.test", full_name="Andrés Mejía")
    client.patch(f"/api/v1/users/{other['id']}", json={"is_active": False}, headers=admin)
    inactive = client.post(
        f"/api/v1/orders/{order['id']}/assign", json={"courier_id": other["id"]}, headers=admin
    )
    assert inactive.status_code == 409

    cancelled = client.patch(
        f"/api/v1/orders/{order['id']}/status",
        json={"status": "CANCELLED", "note": "El cliente canceló la compra"},
        headers=admin,
    ).json()
    assert cancelled["events"][-1]["event_type"] == "CANCELLED"
    assert cancelled["events"][-1]["detail"] == "El cliente canceló la compra"
    closed = client.post(
        f"/api/v1/orders/{order['id']}/assign", json={"courier_id": courier_id}, headers=admin
    )
    assert closed.status_code == 409


def test_courier_sees_and_operates_only_its_route() -> None:
    client = make_client()
    admin, courier, courier_id = merchant_with_courier(client)
    second = create_courier(client, admin, "maria@modacali.test", full_name="María López")

    mine = create_order(client, admin, recipient_name="Cliente Mío")
    theirs = create_order(client, admin, recipient_name="Cliente Ajeno")
    unassigned = create_order(client, admin, recipient_name="Cliente Libre")
    client.post(
        f"/api/v1/orders/{mine['id']}/assign", json={"courier_id": courier_id}, headers=admin
    )
    client.post(
        f"/api/v1/orders/{theirs['id']}/assign", json={"courier_id": second["id"]}, headers=admin
    )

    route = client.get("/api/v1/orders", headers=courier)
    assert route.headers["X-Total-Count"] == "1"
    assert [o["id"] for o in route.json()] == [mine["id"]]
    # courier_id from the query string cannot widen the view
    forced = client.get(f"/api/v1/orders?courier_id={second['id']}", headers=courier)
    assert [o["id"] for o in forced.json()] == [mine["id"]]

    assert client.get(f"/api/v1/orders/{theirs['id']}", headers=courier).status_code == 404
    assert client.get(f"/api/v1/orders/{unassigned['id']}", headers=courier).status_code == 200

    assert client.post(f"/api/v1/orders/{mine['id']}/otp", headers=courier).status_code == 403
    cancel = client.patch(
        f"/api/v1/orders/{mine['id']}/status", json={"status": "CANCELLED"}, headers=courier
    )
    assert cancel.status_code == 403

    started = client.patch(
        f"/api/v1/orders/{mine['id']}/status", json={"status": "IN_TRANSIT"}, headers=courier
    ).json()
    assert started["events"][-1]["actor"] == "Carlos Ríos"

    delivered = client.post(
        f"/api/v1/orders/{mine['id']}/deliver",
        json={"signature_data": SIGNATURE},
        headers=courier,
    )
    assert delivered.status_code == 200
    proof = delivered.json()["delivery_proof"]
    assert proof["courier_id"] == courier_id
    assert proof["courier_name"] == "Carlos Ríos"
    assert delivered.json()["events"][-1]["detail"] == "Firma digital"

    # Taking an unassigned package assigns it to the courier who starts the route.
    taken = client.patch(
        f"/api/v1/orders/{unassigned['id']}/status",
        json={"status": "IN_TRANSIT"},
        headers=courier,
    ).json()
    assert taken["assigned_courier_id"] == courier_id
    assert [e["event_type"] for e in taken["events"]] == ["CREATED", "ASSIGNED", "IN_TRANSIT"]
    assert client.get("/api/v1/orders", headers=courier).headers["X-Total-Count"] == "2"


def test_delivery_proof_endpoint_is_for_the_merchant() -> None:
    client = make_client()
    admin, courier, courier_id = merchant_with_courier(client)
    order = create_order(client, admin)
    client.post(
        f"/api/v1/orders/{order['id']}/assign", json={"courier_id": courier_id}, headers=admin
    )

    assert client.get(f"/api/v1/orders/{order['id']}/proof", headers=admin).status_code == 404

    client.patch(
        f"/api/v1/orders/{order['id']}/status", json={"status": "IN_TRANSIT"}, headers=courier
    )
    client.post(
        f"/api/v1/orders/{order['id']}/deliver", json={"signature_data": SIGNATURE}, headers=courier
    )

    proof = client.get(f"/api/v1/orders/{order['id']}/proof", headers=admin)
    assert proof.status_code == 200
    assert proof.json()["method"] == "SIGNATURE"
    assert proof.json()["courier_name"] == "Carlos Ríos"
    assert proof.json()["signature_data"] == SIGNATURE
    assert client.get(f"/api/v1/orders/{order['id']}/proof", headers=courier).status_code == 403


def test_otp_issue_is_recorded_privately_in_the_timeline() -> None:
    client = make_client()
    admin = login(client, register(client)["user"]["email"])
    order = create_order(client, admin)
    client.patch(
        f"/api/v1/orders/{order['id']}/status", json={"status": "IN_TRANSIT"}, headers=admin
    )
    otp = client.post(f"/api/v1/orders/{order['id']}/otp", headers=admin).json()["otp_code"]
    delivered = client.post(
        f"/api/v1/orders/{order['id']}/deliver", json={"otp_code": otp}, headers=admin
    ).json()
    types = [e["event_type"] for e in delivered["events"]]
    assert types == ["CREATED", "IN_TRANSIT", "OTP_ISSUED", "DELIVERED"]
    assert delivered["events"][-1]["detail"] == "Código OTP"

    public = client.get(f"/api/v1/public/track/{order['tracking_code']}").json()
    assert [e["event_type"] for e in public["events"]] == ["CREATED", "IN_TRANSIT", "DELIVERED"]
    assert public["business_name"] == "Moda Cali"
    assert public["created_at"]
