-- =============================================================================
-- DropFlow — EXPLAIN PLAN Audit Script (Oracle 21c XE)
-- Ejecutar ANTES y DESPUÉS de aplicar 002_performance_indexes.sql
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;
SET LINESIZE 200
SET PAGESIZE 100

-- Activar contexto de tenant para respetar política VPD/RLS
EXEC dropflow.dropflow_tenant_ctx.set_tenant('tienda-cali-01');

-- -----------------------------------------------------------------------------
-- Query 1: Consulta de guía por tenant_id + tracking_code
-- Objetivo: evitar TABLE ACCESS FULL y usar INDEX RANGE SCAN / INDEX UNIQUE SCAN
-- -----------------------------------------------------------------------------
EXPLAIN PLAN SET STATEMENT_ID = 'Q1_TRACKING_LOOKUP' FOR
SELECT id, tracking_code, status, recipient_name, city, updated_at
  FROM dropflow.orders
 WHERE tenant_id = 'tienda-cali-01'
   AND tracking_code = 'DF-ABCD1234';

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', 'Q1_TRACKING_LOOKUP', 'ALL'));

-- -----------------------------------------------------------------------------
-- Query 2: Listado paginado más reciente del Dashboard por tenant_id
-- Objetivo: usar idx_orders_tenant_created_at eliminando SORT ORDER BY costoso
-- -----------------------------------------------------------------------------
EXPLAIN PLAN SET STATEMENT_ID = 'Q2_TENANT_DASHBOARD' FOR
SELECT id, tracking_code, status, recipient_name, created_at
  FROM dropflow.orders
 WHERE tenant_id = 'tienda-cali-01'
 ORDER BY created_at DESC
 FETCH FIRST 20 ROWS ONLY;

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', 'Q2_TENANT_DASHBOARD', 'ALL'));

-- -----------------------------------------------------------------------------
-- Query 3: Filtrado operativo por estado (pedidos en tránsito)
-- Objetivo: usar idx_orders_tenant_status
-- -----------------------------------------------------------------------------
EXPLAIN PLAN SET STATEMENT_ID = 'Q3_STATUS_FILTER' FOR
SELECT id, tracking_code, recipient_name, street, city
  FROM dropflow.orders
 WHERE tenant_id = 'tienda-cali-01'
   AND status = 'IN_TRANSIT'
 ORDER BY created_at DESC;

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', 'Q3_STATUS_FILTER', 'ALL'));
