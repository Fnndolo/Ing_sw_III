-- =============================================================================
-- DropFlow — Migration 004: Initial Seed Tenants for Local / Demo Environments
-- Target PDB: XEPDB1 | Schema: DROPFLOW
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;

MERGE INTO dropflow.tenants t
USING (
    SELECT 'tienda-cali-01' AS tenant_id, 'Tienda Cali Centro' AS business_name, 'ops@tienda-cali-01.dropflow.local' AS contact_email FROM DUAL
    UNION ALL
    SELECT 'otra-tienda', 'Calzado del Sur', 'ops@otra-tienda.dropflow.local' FROM DUAL
    UNION ALL
    SELECT 'calzado-sur-02', 'Calzado Sur 02', 'ops@calzado-sur-02.dropflow.local' FROM DUAL
    UNION ALL
    SELECT 'repuestos-norte-03', 'Repuestos Norte 03', 'ops@repuestos-norte-03.dropflow.local' FROM DUAL
) s
ON (t.tenant_id = s.tenant_id)
WHEN NOT MATCHED THEN
    INSERT (tenant_id, business_name, contact_email, is_active)
    VALUES (s.tenant_id, s.business_name, s.contact_email, 1);

COMMIT;
