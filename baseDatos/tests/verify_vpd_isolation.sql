-- =============================================================================
-- DropFlow — Live verification of VPD/RLS tenant isolation (US-07) on Oracle 21c XE
--
-- Run as the APPLICATION user (policies do not apply to SYS):
--   docker exec -i dropflow-oracle-xe sqlplus -s dropflow/DropFlowLocal2026!@//localhost:1521/XEPDB1 < baseDatos/tests/verify_vpd_isolation.sql
--
-- Inserts two temporary orders (tenants seeded by baseDatos/seeds/dev_tenants.sql),
-- runs the checks and ROLLBACKs: it leaves no data behind. Every line must end in OK.
-- =============================================================================
SET SERVEROUTPUT ON
SET FEEDBACK OFF

DECLARE
    v_count NUMBER;

    PROCEDURE check_eq(p_label IN VARCHAR2, p_actual IN NUMBER, p_expected IN NUMBER) IS
    BEGIN
        DBMS_OUTPUT.PUT_LINE(
            RPAD(p_label, 72, '.') ||
            CASE WHEN p_actual = p_expected THEN ' OK'
                 ELSE ' FALLA (obtenido ' || p_actual || ', esperado ' || p_expected || ')'
            END
        );
    END check_eq;

    PROCEDURE insert_order(p_id IN VARCHAR2, p_tenant IN VARCHAR2, p_code IN VARCHAR2) IS
    BEGIN
        INSERT INTO orders (
            id, tenant_id, tracking_code, recipient_name, recipient_phone,
            street, city, package_description
        ) VALUES (
            p_id, p_tenant, p_code, 'Prueba VPD', '3000000000',
            'Calle Prueba 123', 'Cali', 'Paquete de verificacion VPD'
        );
    END insert_order;
BEGIN
    dropflow_tenant_ctx.set_tenant('tienda-cali-01');
    insert_order('vpd-test-a', 'tienda-cali-01', 'DF-VPDTSTAA');
    dropflow_tenant_ctx.set_tenant('otra-tienda');
    insert_order('vpd-test-b', 'otra-tienda', 'DF-VPDTSTBB');

    -- 1. Without any context the table looks empty.
    dropflow_tenant_ctx.clear_context;
    SELECT COUNT(*) INTO v_count FROM orders WHERE id LIKE 'vpd-test-%';
    check_eq('1. Sin contexto: 0 filas visibles', v_count, 0);

    -- 2. A tenant sees only its own rows, even with a WHERE that targets another tenant.
    dropflow_tenant_ctx.set_tenant('tienda-cali-01');
    SELECT COUNT(*) INTO v_count FROM orders WHERE id LIKE 'vpd-test-%';
    check_eq('2. tienda-cali-01 ve solo su pedido', v_count, 1);
    SELECT COUNT(*) INTO v_count FROM orders WHERE tenant_id = 'otra-tienda' AND id LIKE 'vpd-test-%';
    check_eq('3. tienda-cali-01 no ve pedidos de otra-tienda', v_count, 0);

    -- 3. A tenant cannot modify another tenant's rows.
    UPDATE orders SET status = 'CANCELLED' WHERE id = 'vpd-test-b';
    check_eq('4. UPDATE sobre pedido ajeno afecta 0 filas', SQL%ROWCOUNT, 0);
    DELETE FROM orders WHERE id = 'vpd-test-b';
    check_eq('5. DELETE sobre pedido ajeno afecta 0 filas', SQL%ROWCOUNT, 0);

    -- 4. update_check: a tenant cannot insert rows on behalf of another tenant.
    BEGIN
        insert_order('vpd-test-x', 'otra-tienda', 'DF-VPDTSTXX');
        check_eq('6. INSERT a nombre de otro tenant rechazado', 0, 1);
    EXCEPTION
        WHEN OTHERS THEN
            check_eq('6. INSERT a nombre de otro tenant rechazado (ORA' || SQLCODE || ')', 1, 1);
    END;

    -- 5. Public tracking context exposes exactly one row and cannot write.
    dropflow_tenant_ctx.set_public_tracking('df-vpdtstbb');
    SELECT COUNT(*) INTO v_count FROM orders WHERE id LIKE 'vpd-test-%';
    check_eq('7. Tracking publico DF-VPDTSTBB ve exactamente 1 fila', v_count, 1);
    UPDATE orders SET status = 'CANCELLED' WHERE tracking_code = 'DF-VPDTSTBB';
    check_eq('8. Tracking publico no puede modificar (0 filas)', SQL%ROWCOUNT, 0);

    -- 6. Switching back to a tenant drops the public tracking scope.
    dropflow_tenant_ctx.set_tenant('tienda-cali-01');
    SELECT COUNT(*) INTO v_count FROM orders WHERE tracking_code = 'DF-VPDTSTBB';
    check_eq('9. set_tenant limpia el contexto de tracking publico', v_count, 0);

    ROLLBACK;
    dropflow_tenant_ctx.clear_context;
END;
/
EXIT
