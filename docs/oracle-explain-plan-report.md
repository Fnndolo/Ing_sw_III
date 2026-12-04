# Análisis de Planes de Ejecución (`EXPLAIN PLAN`) — Oracle 21c XE

Documento técnico de optimización de consultas para **US-09 (`SCRUM-157`)** — Corte 2.

## Problema identificado

En un esquema multitenant con políticas VPD/RLS (`tenant_id = SYS_CONTEXT('DROPFLOW_CTX', 'TENANT_ID')`), todas las consultas sobre `dropflow.orders` filtran obligatoriamente por `tenant_id`. Sin índices compuestos encabezados por `tenant_id`, Oracle 21c XE ejecuta `TABLE ACCESS FULL` y `SORT ORDER BY` sobre todo el segmento de pedidos de todos los comercios.

## Estrategia de indexación (`002_performance_indexes.sql`)

| Índice | Columnas | Consulta optimizada | Operación esperada |
| :--- | :--- | :--- | :--- |
| `idx_orders_tenant_tracking` | `(tenant_id, tracking_code)` | Búsqueda de pedido por guía en el comercio | `INDEX RANGE SCAN` |
| `idx_orders_tenant_created_at` | `(tenant_id, created_at DESC)` | Listado paginado del Dashboard PyME | `INDEX RANGE SCAN` sin sort en memoria |
| `idx_orders_tenant_status` | `(tenant_id, status, created_at DESC)` | Panel de pedidos activos (`IN_TRANSIT`) | `INDEX RANGE SCAN` |
| `uq_orders_tracking_code` | `(tracking_code)` | Fallback de tracking público en Cache Miss | `INDEX UNIQUE SCAN` |

## Comparativa esperada (dataset objetivo: 50,000 filas)

| Consulta | Antes (sin índices compuestos) | Después (con índices compuestos + `DBMS_STATS`) | Impacto esperado |
| :--- | :--- | :--- | :--- |
| `Q1_TRACKING_LOOKUP` | `TABLE ACCESS FULL` | `INDEX RANGE SCAN` + `TABLE ACCESS BY INDEX ROWID` | Reducción de costo CPU `> 85%` |
| `Q2_TENANT_DASHBOARD` | `TABLE ACCESS FULL` + `SORT ORDER BY STOPKEY` | `INDEX RANGE SCAN` + `COUNT STOPKEY` | Reducción de costo CPU `> 75%` |
| `Q3_STATUS_FILTER` | `TABLE ACCESS FULL` + `SORT ORDER BY` | `INDEX RANGE SCAN` | Reducción de costo CPU `> 70%` |

## Reproducción en Oracle 21c XE

```bash
# 1. Aplicar esquema multitenant y políticas RLS
sqlplus system/<ORACLE_PWD>@//localhost:1521/XEPDB1 @baseDatos/migrations/001_create_multitenant_schema.sql

# 2. Capturar línea base ANTES de índices
sqlplus dropflow/<PASSWORD>@//localhost:1521/XEPDB1 @baseDatos/tuning/explain_plan_audit.sql

# 3. Aplicar índices compuestos y estadísticas CBO
sqlplus system/<ORACLE_PWD>@//localhost:1521/XEPDB1 @baseDatos/migrations/002_performance_indexes.sql

# 4. Capturar plan optimizado DESPUÉS de índices
sqlplus dropflow/<PASSWORD>@//localhost:1521/XEPDB1 @baseDatos/tuning/explain_plan_audit.sql
```
