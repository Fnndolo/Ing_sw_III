# Integración con Oracle Database 21c XE (US-07)

La API elige el adaptador de persistencia con la variable `STORAGE_BACKEND`:

| Valor | Adaptador | Dónde se usa |
| :--- | :--- | :--- |
| `memory` (por defecto) | `InMemoryOrderRepository` | Pruebas unitarias/BDD, CI y ejecución local sin Docker. |
| `oracle` | `SQLAlchemyOrderRepository` + `python-oracledb` (modo Thin) | Stack de `docker-compose.yml` (forzado en el servicio `api`). |

El composition root es `build_order_repository()` en `backEnd/app/main.py`; el engine lo crea
`backEnd/app/adapters/persistence/oracle_engine.py` (`pool_size=10`, `max_overflow=20`,
`pool_pre_ping=True`). No hace falta Oracle Instant Client.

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

Para añadir una migración nueva (`005_...sql`), agrégala a la lista `scripts` de
`apply_migrations.sh`; se aplicará en el siguiente `docker compose restart oracle-xe`.

`002_performance_indexes.sql` **no** se aplica automáticamente: US-09 exige medir
`EXPLAIN PLAN` antes y después de los índices (ver `docs/oracle-explain-plan-report.md`).

Para recrear la base desde cero (borra todos los datos): `docker compose down -v`.

## Modelo de seguridad VPD/RLS (migración 004)

| Sentencias | Predicado | Contexto que lo habilita |
| :--- | :--- | :--- |
| `SELECT` | `tenant_id = TENANT_ID`, o bien `tracking_code = TRACKING_CODE` | `set_tenant(...)` (API autenticada) o `set_public_tracking(...)` (tracking público). |
| `INSERT`, `UPDATE`, `DELETE` | `tenant_id = TENANT_ID` (`update_check`) | Solo `set_tenant(...)`. |
| Cualquiera, sin contexto | `1 = 0` | — |

- `set_tenant` y `set_public_tracking` son excluyentes: cada uno limpia el atributo del otro.
- El tracking público solo puede leer la fila cuyo código conoce y nunca puede escribir.
- Al devolver una conexión al pool se ejecuta `clear_context` (hook `checkin`), para que una
  sesión reutilizada nunca arrastre el tenant de otra petición.

## Verificación en vivo

```bash
# Aislamiento VPD (como usuario de aplicación; no deja datos: termina en ROLLBACK)
docker exec -i dropflow-oracle-xe sqlplus -s 'dropflow/DropFlowLocal2026!@//localhost:1521/XEPDB1' < baseDatos/tests/verify_vpd_isolation.sql
```

Cada línea debe terminar en `OK` (9 comprobaciones). En Git Bash de Windows, anteponer
`MSYS_NO_PATHCONV=1` a los `docker exec` que llevan rutas.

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

## Credenciales

`DropFlowLocal2026!` es una credencial **solo de desarrollo** (usuario `dropflow` y
SYS/SYSTEM del contenedor). `docker-compose.prod.yml` todavía no está conectado a Oracle;
al hacerlo, la contraseña del usuario de aplicación debe venir de un secreto, no del script de init.
