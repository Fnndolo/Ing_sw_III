# API v1 de DropFlow — endpoints, roles y contrato

Referencia del contrato entre el backend (FastAPI) y el frontend. La documentación interactiva
generada por FastAPI está en `http://localhost:8000/docs`.

- JSON en `snake_case`; fechas ISO-8601 con zona horaria.
- Errores: `{"detail": "<mensaje>"}`. Los mensajes pensados para el usuario final están en español.
- Paginación: `limit`/`offset`; el total sin paginar llega en la cabecera `X-Total-Count`.
- CORS expone `X-Total-Count` y `X-Cache` para que el navegador pueda leerlas.

## Autenticación

| Modo | Cabecera | Uso | Producción (`APP_ENV=production`) |
| :--- | :--- | :--- | :--- |
| JWT | `Authorization: Bearer <token>` | Frontend y cualquier cliente con usuario | Único modo aceptado |
| Integración heredada | `X-Tenant-ID: <tenant>` | Pruebas, BDD y scripts K6 (permisos de administrador, sin usuario) | Rechazado (`401`) |

El JWT (HS256) lleva `sub` (id del usuario), `tenant_id`, `role`, `name` (nombre visible) y
`exp`. Si se envían JWT y `X-Tenant-ID` a la vez y no coinciden: `403`.

Las contraseñas se guardan con scrypt (`hashlib.scrypt`, sal aleatoria de 16 bytes,
`scrypt$n$r$p$sal$hash`). Política mínima: 8 a 128 caracteres, con letras y números.

### Roles

| Acción | ADMIN | COURIER |
| :--- | :---: | :---: |
| Crear pedidos, ver todos los del comercio, guía QR | ✔ | — |
| Ver pedidos | Todos | Solo los asignados a él (en listados); por id también los aún sin asignar |
| Asignar / reasignar repartidor | ✔ | `403` |
| Cambiar estado | Cualquier transición válida | Solo `IN_TRANSIT` (`403` en otro caso) |
| Generar OTP | ✔ | `403` (el comercio se lo da al destinatario) |
| Certificar entrega (firma u OTP) | ✔ | Solo pedidos propios o sin asignar |
| Ver prueba de entrega con firma (`/proof`) | ✔ | `403` |
| Gestionar equipo (`/users`) y dashboard | ✔ | `403` |

Si un repartidor inicia ruta o entrega un pedido **sin asignar**, el pedido queda asignado a él
(evento `ASSIGNED` con su nombre). Un pedido asignado a otro repartidor le responde `404`.

## Tipos comunes

```text
UserOut        = { id, tenant_id, email, full_name, role: "ADMIN"|"COURIER", phone: str|null,
                   is_active: bool, created_at }
SessionUserOut = UserOut + { business_name }
SessionResponse= { access_token, token_type: "bearer", expires_in: int (segundos), user: SessionUserOut }

OrderEventOut  = { id, event_type: "CREATED"|"ASSIGNED"|"IN_TRANSIT"|"DELIVERED"|"CANCELLED"|"OTP_ISSUED",
                   occurred_at, actor: str|null, detail: str }
DeliveryProofOut = { method: "SIGNATURE"|"OTP", courier_id, courier_name: str|null, verified_at, has_signature }
OrderOut       = { id, tenant_id, tracking_code, status, recipient_name, recipient_phone, recipient_email,
                   street, city, neighborhood, reference, package_description, weight_kg,
                   created_at, updated_at, assigned_courier_id: str|null, assigned_courier_name: str|null,
                   delivery_proof: DeliveryProofOut|null, events: OrderEventOut[] }
```

- `events` viene completo (en orden cronológico) en `GET /orders/{id}` y en las respuestas de
  las mutaciones; en el listado llega vacío (`[]`) para no cargar la línea de tiempo de cada fila.
- `actor` es el nombre visible de quien hizo la acción en ese momento (o `"Integración API"`).
- `detail`: `ASSIGNED` → nombre del repartidor; `DELIVERED` → `"Firma digital"` o `"Código OTP"`;
  `CANCELLED` → motivo (`note`), si se envió.

## Autenticación y cuenta

| Método y ruta | Cuerpo | Respuesta |
| :--- | :--- | :--- |
| `POST /api/v1/auth/login` | `{email, password}` | `200 SessionResponse` · `401` "Correo o contraseña incorrectos." · `403` "Tu cuenta está desactivada. Contacta al administrador del comercio." |
| `POST /api/v1/auth/register` | `{business_name (2-150), tenant_id, full_name (2-120), email, password, phone?}` | `201 SessionResponse` (crea el comercio y su primer ADMIN) · `409` "Ese identificador de comercio ya está en uso." · `409` "Ese correo ya está registrado." · `422` validación |
| `GET /api/v1/auth/me` | — (Bearer) | `{subject, tenant_id, role, user: SessionUserOut \| null}` · `401` sin token o con la cuenta desactivada |
| `POST /api/v1/auth/token` | `{username, tenant_id, role}` | Solo pruebas: emite un JWT sin contraseña. **No existe** (`404`) en producción |
| `GET /api/v1/admin/billing-summary` | — (Bearer ADMIN) | `{tenant_id, plan, monthly_fee_cop, status}` |

`tenant_id`: 3 a 50 caracteres en minúscula, dígitos, `-` o `_`. El correo es único en toda la
plataforma y se normaliza (sin espacios, en minúscula).

## Equipo del comercio (solo ADMIN)

| Método y ruta | Cuerpo / parámetros | Respuesta |
| :--- | :--- | :--- |
| `GET /api/v1/users?role=COURIER\|ADMIN` | — | `UserOut[]` ordenados por nombre |
| `POST /api/v1/users` | `{full_name, email, password, phone?, role = "COURIER"}` | `201 UserOut` · `409` correo repetido |
| `PATCH /api/v1/users/{user_id}` | `{full_name?, phone?, is_active?}` (`phone: ""` lo borra) | `UserOut` · `404` si no es del comercio · `409` "No puedes desactivar tu propia cuenta." |

Un usuario desactivado no puede iniciar sesión y `GET /auth/me` deja de aceptar sus tokens.

## Pedidos

| Método y ruta | Cuerpo / parámetros | Respuesta |
| :--- | :--- | :--- |
| `GET /api/v1/orders` | `status?`, `q?`, `courier_id?`, `limit` (1-200, 50), `offset` | `OrderOut[]` + `X-Total-Count` |
| `POST /api/v1/orders` | `{recipient_name, recipient_phone, recipient_email?, street, city, neighborhood?, reference?, package_description, weight_kg}` | `201 OrderOut` (evento `CREATED`) |
| `GET /api/v1/orders/{id}` | — | `OrderOut` con `events` |
| `PATCH /api/v1/orders/{id}/status` | `{status, note?}` | `OrderOut` · `409` transición inválida |
| `POST /api/v1/orders/{id}/assign` | `{courier_id}` (ADMIN) | `OrderOut` · `404` repartidor inexistente · `409` repartidor desactivado o pedido cerrado · `422` el usuario no es repartidor |
| `POST /api/v1/orders/{id}/otp` | — (ADMIN) | `{order_id, tracking_code, otp_code, expires_at}` (evento `OTP_ISSUED`, vigencia 30 min) |
| `POST /api/v1/orders/{id}/deliver` | `{signature_data?}` o `{otp_code?}` | `OrderOut` · `400` OTP inválido/vencido o firma vacía |
| `GET /api/v1/orders/{id}/proof` | — (ADMIN) | `{method, courier_id, courier_name, verified_at, signature_data}` · `404` sin entrega |
| `GET /api/v1/orders/{id}/waybill` | — | Guía con QR: `{order_id, tenant_id, business_name, tracking_code, tracking_url, recipient_name, recipient_phone, delivery_address, package_description, weight_kg, qr_svg, qr_data_uri}` |
| `GET /api/v1/orders/{id}/waybill/qr.svg` | — | SVG del QR para impresora térmica |

- `q` busca (sin distinguir mayúsculas, como texto literal) en código de rastreo, nombre y
  teléfono del destinatario, ciudad y barrio.
- Con token de repartidor, `courier_id` se ignora: siempre se filtra por el propio usuario.
- Estados: `CREATED → IN_TRANSIT → DELIVERED`, y `CANCELLED` desde `CREATED` o `IN_TRANSIT`.

## Dashboard (solo ADMIN)

`GET /api/v1/dashboard/stats`

```json
{
  "generated_at": "2026-12-04T20:00:00Z",
  "totals": { "all": 100, "created": 4, "in_transit": 5, "delivered": 82, "cancelled": 9 },
  "today": { "created": 12, "delivered": 4 },
  "success_rate": 0.9011,
  "avg_delivery_minutes": 142.0,
  "unassigned_open": 2,
  "daily": [ { "date": "2026-11-21", "created": 5, "delivered": 4 }, "… 14 días, el último es hoy" ],
  "top_cities": [ { "city": "Cali", "count": 83 } ],
  "top_neighborhoods": [ { "neighborhood": "Valle del Lili", "count": 9 } ],
  "couriers": [ { "courier_id": "…", "full_name": "Carlos Ríos", "is_active": true,
                  "assigned_open": 3, "delivered_total": 35, "delivered_today": 2 } ]
}
```

- "Hoy" y la serie diaria usan la hora de Colombia (UTC-5 fija; `BUSINESS_UTC_OFFSET_HOURS`).
- `success_rate` = entregados / (entregados + cancelados); `null` si aún no hay pedidos cerrados.
- `avg_delivery_minutes`: promedio entre la creación y la certificación de la entrega.
- `top_cities` (5) y `top_neighborhoods` (6): agrupados sin distinguir mayúsculas, sin vacíos,
  ordenados por cantidad descendente y luego por nombre.
- `couriers`: entregas acreditadas al repartidor asignado, ordenados por entregas totales.

## Tracking público (sin login)

`GET /api/v1/public/track/{tracking_code}` → cabecera `X-Cache: HIT|MISS` (Redis, cache-aside).

```json
{
  "tracking_code": "DF-GQ496RAF", "status": "IN_TRANSIT",
  "city": "Cali", "neighborhood": "Valle del Lili", "package_description": "Kit de maquillaje",
  "business_name": "Tienda Cali Centro",
  "created_at": "…", "updated_at": "…",
  "events": [ { "event_type": "CREATED", "occurred_at": "…" }, { "event_type": "ASSIGNED", "occurred_at": "…" } ]
}
```

No expone teléfonos, nombres de personas ni el evento `OTP_ISSUED`. La caché se invalida al
cambiar el estado, asignar o entregar.

## Datos demo

Con Docker (`docker compose up`), `baseDatos/seeds/dev_users.sql` crea las cuentas y
`backEnd/scripts/seed_demo.py` (se ejecuta antes de arrancar la API, una sola vez) carga ~100
pedidos de los últimos 21 días en `tienda-cali-01`, con asignaciones, entregas con firma u OTP,
cancelaciones y su línea de tiempo. Sin Docker (`STORAGE_BACKEND=memory`, `APP_ENV=development`)
la API carga lo mismo en memoria al arrancar (`SEED_DEMO_DATA=false` lo desactiva).

Contraseña de todas las cuentas demo: **`DropFlow2026!`** (solo desarrollo).

| Correo | Rol | Comercio | Nombre |
| :--- | :--- | :--- | :--- |
| `admin@tiendacali.test` | ADMIN | `tienda-cali-01` (Tienda Cali Centro) | Laura Pérez |
| `carlos.rios@tiendacali.test` | COURIER | `tienda-cali-01` | Carlos Ríos |
| `maria.lopez@tiendacali.test` | COURIER | `tienda-cali-01` | María López |
| `andres.mejia@tiendacali.test` | COURIER (desactivado) | `tienda-cali-01` | Andrés Mejía |
| `admin@otratienda.test` | ADMIN | `otra-tienda` | Jorge Salazar |
