-- =============================================================================
-- DropFlow — Migration 002: Composite B-Tree Indexes for Multitenant Queries
-- Target PDB: XEPDB1 | Schema: DROPFLOW
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;

-- 1. Lookup por comercio y código de guía (soporta predicado RLS tenant_id)
CREATE INDEX dropflow.idx_orders_tenant_tracking
    ON dropflow.orders (tenant_id, tracking_code);

-- 2. Listado cronológico descendente de pedidos por comercio (Dashboard PyME)
CREATE INDEX dropflow.idx_orders_tenant_created_at
    ON dropflow.orders (tenant_id, created_at DESC);

-- 3. Filtrado de pedidos activos por estado dentro del comercio
CREATE INDEX dropflow.idx_orders_tenant_status
    ON dropflow.orders (tenant_id, status, created_at DESC);

-- Recolección de estadísticas para el Cost-Based Optimizer (CBO)
BEGIN
    DBMS_STATS.GATHER_TABLE_STATS(
        ownname          => 'DROPFLOW',
        tabname          => 'ORDERS',
        estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
        cascade          => TRUE
    );
END;
/
