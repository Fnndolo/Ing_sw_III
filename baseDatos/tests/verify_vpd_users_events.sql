-- =============================================================================
-- DropFlow — Live verification of VPD/RLS on USERS and ORDER_EVENTS (migration 005)
--
-- Run as the APPLICATION user (policies do not apply to SYS):
--   docker exec -i dropflow-oracle-xe sqlplus -s dropflow/DropFlowLocal2026!@//localhost:1521/XEPDB1 < baseDatos/tests/verify_vpd_users_events.sql
--
-- Needs the demo accounts of baseDatos/seeds/dev_users.sql. Inserts a temporary order
-- with two events, runs the checks and ROLLBACKs: it leaves no data behind.
-- Every line must end in OK.
-- =============================================================================
SET SERVEROUTPUT ON
SET FEEDBACK OFF

DECLARE
    v_count NUMBER;
    v_total NUMBER;

    PROCEDURE check_eq(p_label IN VARCHAR2, p_actual IN NUMBER, p_expected IN NUMBER) IS
    BEGIN
        DBMS_OUTPUT.PUT_LINE(
            RPAD(p_label, 72, '.') ||
            CASE WHEN p_actual = p_expected THEN ' OK'
                 ELSE ' FALLA (obtenido ' || p_actual || ', esperado ' || p_expected || ')'
            END
        );
    END check_eq;

    PROCEDURE insert_event(p_id IN VARCHAR2, p_tenant IN VARCHAR2, p_type IN VARCHAR2) IS
    BEGIN
        INSERT INTO order_events (id, order_id, tenant_id, event_type, actor)
        VALUES (p_id, 'vpd-evt-order', p_tenant, p_type, 'Prueba VPD');
    END insert_event;
BEGIN
    -- Fixture: one order of tienda-cali-01 with two events.
    dropflow_tenant_ctx.set_tenant('tienda-cali-01');
    INSERT INTO orders (
        id, tenant_id, tracking_code, recipient_name, recipient_phone,
        street, city, package_description
    ) VALUES (
        'vpd-evt-order', 'tienda-cali-01', 'DF-VPDEVT01', 'Prueba VPD', '3000000000',
        'Calle Prueba 123', 'Cali', 'Paquete de verificacion VPD'
    );
    insert_event('vpd-evt-1', 'tienda-cali-01', 'CREATED');
    insert_event('vpd-evt-2', 'tienda-cali-01', 'OTP_ISSUED');

    -- USERS ------------------------------------------------------------------
    dropflow_tenant_ctx.clear_context;
    SELECT COUNT(*) INTO v_count FROM users;
    check_eq('1. Sin contexto: 0 usuarios visibles', v_count, 0);

    dropflow_tenant_ctx.set_tenant('tienda-cali-01');
    SELECT COUNT(*), COUNT(CASE WHEN tenant_id = 'tienda-cali-01' THEN 1 END)
      INTO v_total, v_count FROM users;
    check_eq('2. tienda-cali-01 ve solo usuarios propios (y al menos uno)',
             CASE WHEN v_total = v_count AND v_count > 0 THEN 1 ELSE 0 END, 1);
    SELECT COUNT(*) INTO v_count FROM users WHERE email = 'admin@otratienda.test';
    check_eq('3. tienda-cali-01 no ve usuarios de otra-tienda', v_count, 0);

    UPDATE users SET full_name = 'Hackeado' WHERE email = 'admin@otratienda.test';
    check_eq('4. UPDATE sobre usuario ajeno afecta 0 filas', SQL%ROWCOUNT, 0);

    BEGIN
        INSERT INTO users (id, tenant_id, email, full_name, role, password_hash)
        VALUES ('vpd-user-x', 'otra-tienda', 'intruso@otratienda.test', 'Intruso',
                'ADMIN', 'scrypt$1$1$1$x$y');
        check_eq('5. INSERT de usuario para otro tenant rechazado', 0, 1);
    EXCEPTION
        WHEN OTHERS THEN
            check_eq('5. INSERT de usuario para otro tenant rechazado (ORA' || SQLCODE || ')', 1, 1);
    END;

    dropflow_tenant_ctx.set_login_email('  ADMIN@OtraTienda.test ');
    SELECT COUNT(*) INTO v_count FROM users;
    check_eq('6. Contexto de login ve exactamente 1 usuario (su correo)', v_count, 1);
    UPDATE users SET is_active = 0 WHERE email = 'admin@otratienda.test';
    check_eq('7. Contexto de login no puede modificar (0 filas)', SQL%ROWCOUNT, 0);
    SELECT COUNT(*) INTO v_count FROM orders;
    check_eq('8. Contexto de login no ve pedidos', v_count, 0);

    dropflow_tenant_ctx.set_tenant('tienda-cali-01');
    SELECT COUNT(*) INTO v_count FROM users WHERE email = 'admin@otratienda.test';
    check_eq('9. set_tenant limpia el contexto de login', v_count, 0);

    -- ORDER_EVENTS -----------------------------------------------------------
    SELECT COUNT(*) INTO v_count FROM order_events WHERE order_id = 'vpd-evt-order';
    check_eq('10. tienda-cali-01 ve los eventos de su pedido', v_count, 2);

    dropflow_tenant_ctx.set_tenant('otra-tienda');
    SELECT COUNT(*) INTO v_count FROM order_events WHERE order_id = 'vpd-evt-order';
    check_eq('11. otra-tienda no ve eventos ajenos', v_count, 0);
    BEGIN
        insert_event('vpd-evt-x', 'tienda-cali-01', 'CANCELLED');
        check_eq('12. INSERT de evento para otro tenant rechazado', 0, 1);
    EXCEPTION
        WHEN OTHERS THEN
            check_eq('12. INSERT de evento para otro tenant rechazado (ORA' || SQLCODE || ')', 1, 1);
    END;

    dropflow_tenant_ctx.set_public_tracking('df-vpdevt01');
    SELECT COUNT(*) INTO v_count FROM order_events;
    check_eq('13. Tracking publico ve solo los eventos de su guia', v_count, 2);
    DELETE FROM order_events WHERE order_id = 'vpd-evt-order';
    check_eq('14. Tracking publico no puede borrar eventos (0 filas)', SQL%ROWCOUNT, 0);
    SELECT COUNT(*) INTO v_count FROM users;
    check_eq('15. Tracking publico no ve usuarios', v_count, 0);

    ROLLBACK;
    dropflow_tenant_ctx.clear_context;
END;
/
EXIT
