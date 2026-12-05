# Integración con Oracle Database 21c XE (US-07)

La API elige el adaptador de persistencia con la variable `STORAGE_BACKEND`:

| Valor | Adaptador | Dónde se usa |
| :--- | :--- | :--- |
| `memory` (por defecto) | `InMemoryOrderRepository` | Pruebas unitarias/BDD, CI y ejecución local sin Docker. |
| `oracle` | `SQLAlchemyOrderRepository` + `python-oracledb` (modo Thin) | Stack de `docker-compose.yml` (forzado en el servicio `api`). |

El composition root es `build_persistence()` en `backEnd/app/main.py`: con `oracle` crea un solo
engine (`backEnd/app/adapters/persistence/oracle_engine.py`, `pool_size=10`, `max_overflow=20`,
`pool_pre_ping=True`) compartido por los repositorios de pedidos, usuarios y comercios. No hace
falta Oracle Instant Client.

## Levantar el stack

```bash
docker compose up --build -d
docker compose ps        # esperar a que dropflow-oracle-xe aparezca como (healthy)
```

- La imagen `express:21.3.0-xe` pesa ~15 GB y trae la base **preconstruida**; la primera
  descarga es lo que más tarda. Después, Oracle queda listo en segundos.
- El healthcheck de Oracle solo pasa a `healthy` cuando el esquema y los tenants semilla existen,
  así que la API no arranca contra una base a medio crear.
- Requiere ~2–4 GB de RAM libres para Docker.

### Migraciones automáticas

Como la base viene preconstruida, la imagen **nunca** ejecuta `/opt/oracle/scripts/setup`; solo
ejecuta `/opt/oracle/scripts/startup`, en **cada** arranque. Por eso `docker-compose.yml` monta
`baseDatos/scripts/apply_migrations.sh` en `startup`: aplica cada script pendiente **una sola vez**
y lo registra en `DROPFLOW.SCHEMA_MIGRATIONS` (en los siguientes arranques imprime `skip`).
Si un script falla, se detiene y no aplica los siguientes. Salida: `docker logs dropflow-oracle-xe | grep dropflow-migrations`.

| # | Archivo | Qué hace |
| :--- | :--- | :--- |
| 0 | `baseDatos/init/01_init_dropflow.sql` | Crea el usuario `dropflow` en `XEPDB1` (idempotente, corre siempre). |
| 1 | `baseDatos/migrations/001_create_multitenant_schema.sql` | Tablas `tenants` y `orders`, contexto `DROPFLOW_CTX`, política VPD inicial. |
| 2 | `baseDatos/migrations/003_delivery_proofs.sql` | Columnas de OTP y firma digital. |
| 3 | `baseDatos/migrations/004_public_tracking_vpd.sql` | Divide la política VPD (SELECT / DML) para permitir el tracking público. |
| 4 | `baseDatos/seeds/dev_tenants.sql` | Tenants de desarrollo: `tienda-cali-01`, `otra-tienda`, `calzado-sur-02`, `repuestos-norte-03`, `smoke-tenant-01`. |
| 5 | `baseDatos/migrations/005_users_events_assignment.sql` | Tablas `users` y `order_events`, columna `orders.assigned_courier_id`, políticas VPD nuevas y línea de tiempo retroactiva para los pedidos existentes. |
| 6 | `baseDatos/seeds/dev_users.sql` | Cuentas demo (administradores y repartidores, contraseña `DropFlow2026!`). |

El healthcheck de `oracle-xe` espera a que el **último** script de la lista quede registrado
(`dev_users.sql`); al agregar uno nuevo, actualiza también esa consulta en `docker-compose.yml`.

Después, el servicio `api` ejecuta `backEnd/scripts/seed_demo.py` antes de `uvicorn`: carga una
sola vez ~100 pedidos de los últimos 21 días en `tienda-cali-01` (con asignaciones, entregas y
eventos) para que el dashboard tenga datos. Si falla, solo imprime una advertencia y la API arranca.

Para añadir una migración nueva (`006_...sql`), agrégala al final de la lista `scripts` de
`apply_migrations.sh` (y al healthcheck); se aplicará en el siguiente `docker compose restart oracle-xe`.

Los literales con tildes de los scripts usan `TO_CHAR(UNISTR('Mar\00eda'))`: SQL*Plus dentro del
contenedor no garantiza un `NLS_LANG` UTF-8 y los caracteres acentuados se dañarían. `UNISTR`
devuelve `NVARCHAR2`; sin `TO_CHAR`, mezclarlo con texto normal en un `CASE` o un `UNION ALL`
falla con `ORA-12704: character set mismatch`.

`002_performance_indexes.sql` **no** se aplica automáticamente: US-09 exige medir
`EXPLAIN PLAN` antes y después de los índices (ver `docs/oracle-explain-plan-report.md`).

Para recrear la base desde cero (borra todos los datos): `docker compose down -v`.

## Modelo de seguridad VPD/RLS (migraciones 004 y 005)

El paquete `dropflow.dropflow_tenant_ctx` tiene tres modos **excluyentes** (cada `set_*` limpia
los otros atributos de `DROPFLOW_CTX`):

| Modo | Procedimiento | Quién lo usa |
| :--- | :--- | :--- |
| Comercio | `set_tenant(tenant_id)` | Toda petición autenticada |
| Tracking público | `set_public_tracking(tracking_code)` | `GET /api/v1/public/track/{code}` |
| Login | `set_login_email(email)` | Inicio de sesión y verificación de correo único |

| Tabla | `SELECT` | `INSERT`, `UPDATE`, `DELETE` (`update_check`) |
| :--- | :--- | :--- |
| `orders` | `tenant_id = TENANT_ID`, o `tracking_code = TRACKING_CODE` | `tenant_id = TENANT_ID` |
| `users` | `tenant_id = TENANT_ID`, o `email = LOGIN_EMAIL` | `tenant_id = TENANT_ID` |
| `order_events` | `tenant_id = TENANT_ID`, o eventos del pedido cuyo `tracking_code = TRACKING_CODE` | `tenant_id = TENANT_ID` |

- Sin contexto, todos los predicados devuelven `1 = 0`. `tenants` no tiene VPD (solo metadatos del comercio).
- El tracking público solo lee la fila (y sus eventos) cuyo código conoce y nunca puede escribir.
- El login solo ve la fila de **su** correo, no puede modificarla y no ve pedidos.
- Las llaves foráneas (`fk_orders_courier`, `fk_users_tenant`, `fk_order_events_*`) las valida
  Oracle aunque VPD oculte la fila padre.
- Al devolver una conexión al pool se ejecuta `clear_context` (hook `checkin`), para que una
  sesión reutilizada nunca arrastre el tenant de otra petición.

## Verificación en vivo

```bash
# Aislamiento VPD (como usuario de aplicación; no deja datos: termina en ROLLBACK)
docker exec -i dropflow-oracle-xe sqlplus -s 'dropflow/DropFlowLocal2026!@//localhost:1521/XEPDB1' < baseDatos/tests/verify_vpd_isolation.sql
```

Cada línea debe terminar en `OK` (9 comprobaciones). En Git Bash de Windows, anteponer
`MSYS_NO_PATHCONV=1` a los `docker exec` que llevan rutas.

```bash
# Aislamiento de usuarios y eventos (migración 005); también termina en ROLLBACK
docker exec -i dropflow-oracle-xe sqlplus -s 'dropflow/DropFlowLocal2026!@//localhost:1521/XEPDB1' < baseDatos/tests/verify_vpd_users_events.sql
```

15 comprobaciones: usuarios invisibles sin contexto, cada comercio ve solo su equipo, el login
ve exactamente su fila y no puede escribir, `INSERT` cruzado rechazado (`ORA-28115`), eventos
aislados por comercio y el tracking público ve solo los eventos de su guía.

Resultado obtenido el 2026-12-04 (Docker Desktop, Windows 11):

```text
1. Sin contexto: 0 filas visibles....................................... OK
2. tienda-cali-01 ve solo su pedido..................................... OK
3. tienda-cali-01 no ve pedidos de otra-tienda.......................... OK
4. UPDATE sobre pedido ajeno afecta 0 filas............................. OK
5. DELETE sobre pedido ajeno afecta 0 filas............................. OK
6. INSERT a nombre de otro tenant rechazado (ORA-28115)................. OK
7. Tracking publico DF-VPDTSTBB ve exactamente 1 fila................... OK
8. Tracking publico no puede modificar (0 filas)........................ OK
9. set_tenant limpia el contexto de tracking publico.................... OK
```

También se comprobó contra la API real: el pedido persiste tras reiniciar `dropflow-api` y
`dropflow-oracle-xe`; el tracking público responde `X-Cache: MISS` → `HIT` y se invalida al
cambiar de estado; las entregas con OTP y con firma (CLOB) quedan en `DELIVERED`; otro tenant
recibe `404` sobre pedidos ajenos y un tenant no registrado recibe `403`.

## Errores manejados

| Situación | Respuesta de la API |
| :--- | :--- |
| `POST /api/v1/orders` con un tenant que no existe en `dropflow.tenants` (`ORA-02291`) | `403 Forbidden` — *Tenant '…' is not registered in DropFlow.* |
| Barrio o referencia vacíos (Oracle guarda `''` como `NULL`) | Se devuelven como `""`. |
| Fechas guardadas sin fracción de segundo | SQLAlchemy envía el tipo genérico `DateTime` como `DATE` de Oracle; los modelos usan `TIMESTAMP(timezone=True)` para conservar los microsegundos (y el orden de los eventos del mismo segundo). |
| Zona horaria de la sesión | python-oracledb no envía la zona del `datetime`; el engine fija `TIME_ZONE = '+00:00'` al abrir cada conexión porque el dominio trabaja en UTC. |
| Correo repetido al crear un usuario (`uq_users_email`) | `409` — *Ese correo ya está registrado.* |
| Comercio repetido al registrarse (PK de `tenants`) | `409` — *Ese identificador de comercio ya está en uso.* |

## Credenciales

`DropFlowLocal2026!` es una credencial **solo de desarrollo** (usuario `dropflow` y
SYS/SYSTEM del contenedor). Las cuentas demo de la aplicación (`DropFlow2026!`) están en
[`docs/api-v1.md`](api-v1.md#datos-demo). `docker-compose.prod.yml` todavía no está conectado a Oracle;
al hacerlo, la contraseña del usuario de aplicación debe venir de un secreto, no del script de init.
