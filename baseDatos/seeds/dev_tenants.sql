-- =============================================================================
-- DropFlow — Seed: development tenants (idempotent)
-- Target PDB: XEPDB1 | Schema: DROPFLOW
--
-- orders.tenant_id has FK fk_orders_tenant -> tenants.tenant_id, so every tenant
-- used by the dashboard, the PWA, the BDD suite and the K6 scripts must exist.
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;

MERGE INTO dropflow.tenants t
USING (
    SELECT 'tienda-cali-01' AS tenant_id, 'Tienda Cali 01' AS business_name,
           'contacto@tienda-cali-01.test' AS contact_email FROM dual
    UNION ALL
    SELECT 'otra-tienda', 'Otra Tienda', 'contacto@otra-tienda.test' FROM dual
    UNION ALL
    SELECT 'calzado-sur-02', 'Calzado Sur 02', 'contacto@calzado-sur-02.test' FROM dual
    UNION ALL
    SELECT 'repuestos-norte-03', 'Repuestos Norte 03', 'contacto@repuestos-norte-03.test' FROM dual
    UNION ALL
    SELECT 'smoke-tenant-01', 'Smoke Test Tenant', 'qa@smoke-tenant-01.test' FROM dual
) s
ON (t.tenant_id = s.tenant_id)
WHEN NOT MATCHED THEN
    INSERT (tenant_id, business_name, contact_email)
    VALUES (s.tenant_id, s.business_name, s.contact_email);

COMMIT;
