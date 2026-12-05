"""Deterministic demo dataset: two merchants, their team and ~100 realistic Cali orders.

Shared by the in-memory backend (seeded at startup in development) and by
`scripts/seed_demo.py` (Oracle). Account ids and the password hashes in
baseDatos/seeds/dev_users.sql match the constants below.

Order ids and tracking codes come from a fixed-seed RNG, so re-running the seeder finds
its own first tracking code and does nothing (idempotent). Timestamps are relative to
"now": orders spread over the last 21 days, with today's still on the road.
`random` only shapes demo data here; nothing is security-sensitive.
"""

import base64
import random  # nosec B311
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

from app.domain.entities.auth import UserRole
from app.domain.entities.order import (
    Address,
    DeliveryMethod,
    DeliveryProof,
    Order,
    OrderEvent,
    OrderEventType,
    OrderStatus,
    Recipient,
)
from app.domain.entities.tenant import Tenant
from app.domain.entities.user import User
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode
from app.ports.output.order_repository import OrderRepositoryPort
from app.ports.output.password_hasher import PasswordHasherPort
from app.ports.output.tenant_repository import TenantRepositoryPort
from app.ports.output.user_repository import UserRepositoryPort

# Published demo credential (development seed only, documented in docs/api-v1.md).
DEMO_PASSWORD = "DropFlow2026!"  # nosec B105
DEMO_TENANT_ID = "tienda-cali-01"
DEMO_DAYS = 21
_SEED = 2026
_TRACKING_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_LOCAL_TZ = timezone(timedelta(hours=-5))


@dataclass(frozen=True, slots=True)
class DemoTenant:
    tenant_id: str
    business_name: str
    contact_email: str


@dataclass(frozen=True, slots=True)
class DemoUser:
    id: str
    tenant_id: str
    email: str
    full_name: str
    role: UserRole
    phone: str
    is_active: bool = True


DEMO_TENANTS = (
    DemoTenant(DEMO_TENANT_ID, "Tienda Cali Centro", "contacto@tienda-cali-01.test"),
    DemoTenant("otra-tienda", "Otra Tienda", "contacto@otra-tienda.test"),
)

ADMIN = DemoUser(
    "f4e831c9-a5e5-5c98-a290-11f571e80f06",
    DEMO_TENANT_ID,
    "admin@tiendacali.test",
    "Laura Pérez",
    UserRole.ADMIN,
    "3104567890",
)
CARLOS = DemoUser(
    "79336761-5181-5a77-9b84-81521a882230",
    DEMO_TENANT_ID,
    "carlos.rios@tiendacali.test",
    "Carlos Ríos",
    UserRole.COURIER,
    "3157781234",
)
MARIA = DemoUser(
    "c0b6a8d6-415f-54d0-8d88-5f9a5f33f838",
    DEMO_TENANT_ID,
    "maria.lopez@tiendacali.test",
    "María López",
    UserRole.COURIER,
    "3016652290",
)
ANDRES = DemoUser(
    "5b9aae31-3202-5f2b-9c37-bcee09cd32e0",
    DEMO_TENANT_ID,
    "andres.mejia@tiendacali.test",
    "Andrés Mejía",
    UserRole.COURIER,
    "3209914477",
    is_active=False,
)
OTHER_ADMIN = DemoUser(
    "ae6451ac-9dad-5517-9535-b1e30fa92da0",
    "otra-tienda",
    "admin@otratienda.test",
    "Jorge Salazar",
    UserRole.ADMIN,
    "3112203344",
)
DEMO_USERS = (ADMIN, CARLOS, MARIA, ANDRES, OTHER_ADMIN)

_FIRST_NAMES = (
    "Ana",
    "Camila",
    "Valentina",
    "Daniela",
    "Sofía",
    "Isabella",
    "Mariana",
    "Laura",
    "Juan",
    "Santiago",
    "Sebastián",
    "Andrés",
    "Felipe",
    "Mateo",
    "Alejandro",
    "Diego",
    "Natalia",
    "Paula",
    "Carolina",
    "Jorge",
    "Luis",
    "Manuela",
    "Gabriela",
    "Esteban",
)
_LAST_NAMES = (
    "Gómez",
    "Rodríguez",
    "Martínez",
    "García",
    "López",
    "Hernández",
    "Ramírez",
    "Torres",
    "Vargas",
    "Rojas",
    "Moreno",
    "Castillo",
    "Muñoz",
    "Ortiz",
    "Cárdenas",
    "Valencia",
    "Ospina",
    "Arango",
    "Mejía",
    "Restrepo",
    "Zapata",
    "Quintero",
    "Salazar",
    "Cifuentes",
)
# (neighborhood, city, weight)
_DESTINATIONS = (
    ("San Fernando", "Cali", 6),
    ("Granada", "Cali", 5),
    ("El Peñón", "Cali", 4),
    ("San Antonio", "Cali", 4),
    ("Ciudad Jardín", "Cali", 5),
    ("El Ingenio", "Cali", 6),
    ("Pance", "Cali", 3),
    ("El Limonar", "Cali", 5),
    ("Tequendama", "Cali", 4),
    ("Versalles", "Cali", 4),
    ("Santa Mónica", "Cali", 3),
    ("Valle del Lili", "Cali", 7),
    ("Capri", "Cali", 3),
    ("Normandía", "Cali", 2),
    ("Champagnat", "Cali", 3),
    ("La Flora", "Cali", 5),
    ("Chipichape", "Cali", 3),
    ("Los Cristales", "Cali", 2),
    ("Meléndez", "Cali", 3),
    ("Prados del Norte", "Cali", 3),
    ("Alameda", "Cali", 2),
    ("Alfaguara", "Jamundí", 3),
    ("Ciudad Country", "Jamundí", 2),
    ("Zamorano", "Palmira", 2),
    ("Centro", "Palmira", 1),
    ("Belalcázar", "Yumbo", 1),
)
_STREET_TYPES = ("Calle", "Carrera", "Avenida", "Diagonal", "Transversal")
_REFERENCES = (
    "",
    "",
    "",
    "Portería principal",
    "Apto 302, torre B",
    "Casa esquinera de rejas negras",
    "Local 5, frente al parque",
    "Oficina 801",
    "Dejar con el vigilante",
    "Conjunto Los Robles",
)
# (description, min_kg, max_kg)
_PACKAGES = (
    ("Tenis deportivos talla 40", 0.8, 1.4),
    ("Audífonos inalámbricos", 0.2, 0.5),
    ("Kit de maquillaje", 0.4, 0.9),
    ("Chaqueta impermeable", 0.6, 1.2),
    ("Bolso de cuero", 0.7, 1.5),
    ("Juego de sábanas doble", 1.2, 2.2),
    ("Licuadora de 10 velocidades", 2.8, 4.2),
    ("Repuesto freno delantero", 1.5, 3.0),
    ("Caja de libros escolares", 3.0, 6.5),
    ("Reloj inteligente", 0.2, 0.4),
    ("Perfume 100 ml", 0.3, 0.6),
    ("Set de ollas antiadherentes", 3.5, 6.0),
    ("Camisetas estampadas x3", 0.5, 0.9),
    ("Teclado mecánico", 0.9, 1.4),
    ("Cafetera de goteo", 1.8, 2.9),
    ("Mercado de tienda saludable", 4.0, 9.5),
    ("Juguete didáctico", 0.6, 1.8),
    ("Lámpara de escritorio", 1.0, 2.0),
)
# Today's board is fixed so the dashboard always shows work in every state.
_TODAY_STATUSES = (
    OrderStatus.DELIVERED,
    OrderStatus.IN_TRANSIT,
    OrderStatus.CREATED,
    OrderStatus.DELIVERED,
    OrderStatus.IN_TRANSIT,
    OrderStatus.CREATED,
    OrderStatus.DELIVERED,
    OrderStatus.IN_TRANSIT,
    OrderStatus.CANCELLED,
    OrderStatus.CREATED,
    OrderStatus.DELIVERED,
    OrderStatus.CREATED,
)
_TODAY_UNASSIGNED = frozenset({2, 9})
_CANCEL_REASONS = (
    "El cliente canceló la compra",
    "Dirección incompleta, el cliente no respondió",
    "Producto agotado en bodega",
    "El cliente pidió cambio de talla",
)


class _Ids:
    """Deterministic ids/codes, independent of the clock (keeps the seeder idempotent)."""

    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)  # nosec B311

    def uuid(self) -> str:
        return str(uuid.UUID(int=self._rng.getrandbits(128), version=4))

    def tracking_code(self) -> TrackingCode:
        suffix = "".join(self._rng.choice(_TRACKING_ALPHABET) for _ in range(8))
        return TrackingCode(f"DF-{suffix}")


def _signature_svg(rng: random.Random) -> str:
    """A hand-drawn-looking signature as an SVG data URI (what the courier PWA stores)."""
    x, y = 30, 90 + rng.randint(-10, 10)
    path = [f"M{x} {y}"]
    for _ in range(rng.randint(5, 8)):
        cx1, cy1 = x + rng.randint(10, 40), y + rng.randint(-60, 40)
        cx2, cy2 = x + rng.randint(20, 60), y + rng.randint(-40, 60)
        x, y = x + rng.randint(30, 55), 90 + rng.randint(-25, 25)
        path.append(f"C{cx1} {cy1} {cx2} {cy2} {x} {y}")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 160">'
        f'<path d="{" ".join(path)}" fill="none" stroke="#0f172a" stroke-width="3" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def _pick_status(rng: random.Random, days_ago: int, index: int) -> OrderStatus:
    if days_ago == 0:
        return _TODAY_STATUSES[index % len(_TODAY_STATUSES)]
    roll = rng.random()
    if days_ago >= 2:
        return OrderStatus.DELIVERED if roll < 0.92 else OrderStatus.CANCELLED
    if roll < 0.80:
        return OrderStatus.DELIVERED
    return OrderStatus.CANCELLED if roll < 0.88 else OrderStatus.IN_TRANSIT


def _pick_courier(rng: random.Random, days_ago: int) -> DemoUser:
    if days_ago > 10 and rng.random() < 0.25:
        return ANDRES  # deactivated last week, but still has delivery history
    return CARLOS if rng.random() < 0.55 else MARIA


def _orders_per_day(rng: random.Random, day: datetime, days_ago: int) -> int:
    if days_ago == 0:
        return len(_TODAY_STATUSES)
    return rng.randint(1, 3) if day.weekday() == 6 else rng.randint(3, 7)


def build_demo_orders(now: datetime | None = None, seed: int = _SEED) -> list[Order]:
    """Build the demo orders for DEMO_TENANT_ID (no persistence)."""
    now = (now or datetime.now(UTC)).astimezone(UTC)
    ids = _Ids(seed)
    rng = random.Random(seed + 1)  # nosec B311
    local_today = now.astimezone(_LOCAL_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    orders: list[Order] = []

    for days_ago in range(DEMO_DAYS - 1, -1, -1):
        day = local_today - timedelta(days=days_ago)
        for index in range(_orders_per_day(rng, day, days_ago)):
            orders.append(_build_order(ids, rng, now, day, days_ago, index))
    return orders


def _build_order(
    ids: _Ids,
    rng: random.Random,
    now: datetime,
    day: datetime,
    days_ago: int,
    index: int,
) -> Order:
    order_id, tracking_code = ids.uuid(), ids.tracking_code()
    status = _pick_status(rng, days_ago, index)
    courier = _pick_courier(rng, days_ago)
    # Two of today's new orders still wait for a courier (the "sin asignar" queue).
    assigned = not (days_ago == 0 and index in _TODAY_UNASSIGNED)
    neighborhood, city, _ = rng.choices(_DESTINATIONS, weights=[d[2] for d in _DESTINATIONS])[0]
    description, min_kg, max_kg = rng.choice(_PACKAGES)
    first, last = rng.choice(_FIRST_NAMES), rng.choice(_LAST_NAMES)
    method = DeliveryMethod.SIGNATURE if rng.random() < 0.6 else DeliveryMethod.OTP
    signature = _signature_svg(rng)
    # Minutes between milestones: assign, start route, deliver, cancel.
    gaps = (rng.randint(5, 40), rng.randint(10, 60), rng.randint(20, 150), rng.randint(30, 300))

    if days_ago == 0:
        # Today: anchor to "now" so every milestone already happened.
        busy = {
            OrderStatus.CREATED: gaps[0],
            OrderStatus.IN_TRANSIT: gaps[0] + gaps[1],
            OrderStatus.DELIVERED: gaps[0] + gaps[1] + gaps[2],
            OrderStatus.CANCELLED: gaps[3],
        }[status]
        created_at = now - timedelta(minutes=busy + rng.randint(5, 180))
    else:
        created_at = (day + timedelta(minutes=rng.randint(7 * 60, 18 * 60 + 30))).astimezone(UTC)

    order = Order(
        id=order_id,
        tenant_id=TenantId(DEMO_TENANT_ID),
        tracking_code=tracking_code,
        recipient=Recipient(
            full_name=f"{first} {last}",
            phone=f"3{rng.randint(0, 2)}{rng.randint(0, 9)}{rng.randint(1000000, 9999999)}",
            email=f"{first}.{last}@correo.test".lower() if rng.random() < 0.4 else None,
        ),
        address=Address(
            street=(
                f"{rng.choice(_STREET_TYPES)} {rng.randint(1, 120)} # "
                f"{rng.randint(1, 99)}-{rng.randint(1, 99)}"
            ),
            city=city,
            neighborhood=neighborhood,
            reference=rng.choice(_REFERENCES),
        ),
        package_description=description,
        weight_kg=round(rng.uniform(min_kg, max_kg), 2),
        created_at=created_at,
        updated_at=created_at,
    )
    events = [OrderEvent(OrderEventType.CREATED, created_at, ADMIN.full_name, "", ids.uuid())]
    moment = created_at

    if status == OrderStatus.CANCELLED:
        moment = created_at + timedelta(minutes=gaps[3])
        events.append(
            OrderEvent(
                OrderEventType.CANCELLED,
                moment,
                ADMIN.full_name,
                rng.choice(_CANCEL_REASONS),
                ids.uuid(),
            )
        )
    elif assigned:
        moment = created_at + timedelta(minutes=gaps[0])
        order.assigned_courier_id = courier.id
        events.append(
            OrderEvent(
                OrderEventType.ASSIGNED, moment, ADMIN.full_name, courier.full_name, ids.uuid()
            )
        )
        if status in (OrderStatus.IN_TRANSIT, OrderStatus.DELIVERED):
            moment += timedelta(minutes=gaps[1])
            events.append(
                OrderEvent(OrderEventType.IN_TRANSIT, moment, courier.full_name, "", ids.uuid())
            )
        if status == OrderStatus.DELIVERED:
            if method == DeliveryMethod.OTP:
                events.append(
                    OrderEvent(
                        OrderEventType.OTP_ISSUED,
                        moment + timedelta(minutes=2),
                        ADMIN.full_name,
                        "",
                        ids.uuid(),
                    )
                )
            moment += timedelta(minutes=gaps[2])
            events.append(
                OrderEvent(
                    OrderEventType.DELIVERED,
                    moment,
                    courier.full_name,
                    "Firma digital" if method == DeliveryMethod.SIGNATURE else "Código OTP",
                    ids.uuid(),
                )
            )
            order.delivery_proof = DeliveryProof(
                method=method,
                courier_id=courier.id,
                verified_at=moment,
                signature_data=signature if method == DeliveryMethod.SIGNATURE else None,
            )

    order.status = status
    order.updated_at = moment
    order.events = events
    return order


def ensure_demo_accounts(
    tenants: TenantRepositoryPort,
    users: UserRepositoryPort,
    hasher: PasswordHasherPort,
) -> int:
    """Create the demo merchants and users that do not exist yet. Returns users created."""
    for demo in DEMO_TENANTS:
        if tenants.get(TenantId(demo.tenant_id)) is None:
            tenants.save(
                Tenant(
                    tenant_id=TenantId(demo.tenant_id),
                    business_name=demo.business_name,
                    contact_email=demo.contact_email,
                )
            )
    created = 0
    password_hash: str | None = None
    for demo in DEMO_USERS:
        if users.get_by_email(demo.email) is not None:
            continue
        password_hash = password_hash or hasher.hash(DEMO_PASSWORD)
        users.save(
            User(
                id=demo.id,
                tenant_id=TenantId(demo.tenant_id),
                email=demo.email,
                full_name=demo.full_name,
                role=demo.role,
                password_hash=password_hash,
                phone=demo.phone,
                is_active=demo.is_active,
            )
        )
        created += 1
    return created


def seed_demo_orders(orders: OrderRepositoryPort, now: datetime | None = None) -> int:
    """Persist the demo orders once. Returns how many were inserted (0 if already there)."""
    dataset = build_demo_orders(now)
    if orders.get_by_tracking_code(dataset[0].tracking_code) is not None:
        return 0
    for order in dataset:
        orders.save(order)
    return len(dataset)


def seed_demo_dataset(
    tenants: TenantRepositoryPort,
    users: UserRepositoryPort,
    orders: OrderRepositoryPort,
    hasher: PasswordHasherPort,
    now: datetime | None = None,
) -> int:
    """Accounts first (orders reference the couriers), then orders."""
    ensure_demo_accounts(tenants, users, hasher)
    return seed_demo_orders(orders, now)
