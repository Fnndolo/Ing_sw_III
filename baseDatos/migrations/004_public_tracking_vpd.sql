-- =============================================================================
-- DropFlow — Migration 004: Public tracking read path under VPD/RLS (Oracle 21c XE)
-- Target PDB: XEPDB1 | Schema: DROPFLOW
--
-- Problem: the single policy from 001 returns '1 = 0' when no TENANT_ID is set,
-- so GET /api/v1/public/track/{code} (no login, tenant unknown) found nothing.
--
-- Solution: split the policy by statement type.
--   * SELECT        -> tenant_id = TENANT_ID, or (public path only) the single row
--                      whose tracking_code = TRACKING_CODE. No context => 1 = 0.
--   * INSERT/UPDATE/DELETE -> tenant_id = TENANT_ID only (update_check enforced).
-- set_tenant and set_public_tracking are mutually exclusive: each clears the other.
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;

CREATE OR REPLACE PACKAGE dropflow.dropflow_tenant_ctx AS
    PROCEDURE set_tenant(p_tenant_id IN VARCHAR2);
    PROCEDURE set_public_tracking(p_tracking_code IN VARCHAR2);
    PROCEDURE clear_tenant;
    PROCEDURE clear_context;
    FUNCTION tenant_rls_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2;
    FUNCTION select_rls_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2;
END dropflow_tenant_ctx;
/

CREATE OR REPLACE PACKAGE BODY dropflow.dropflow_tenant_ctx AS
    PROCEDURE set_tenant(p_tenant_id IN VARCHAR2) IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TRACKING_CODE');
        DBMS_SESSION.SET_CONTEXT('DROPFLOW_CTX', 'TENANT_ID', LOWER(TRIM(p_tenant_id)));
    END set_tenant;

    PROCEDURE set_public_tracking(p_tracking_code IN VARCHAR2) IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TENANT_ID');
        DBMS_SESSION.SET_CONTEXT('DROPFLOW_CTX', 'TRACKING_CODE', UPPER(TRIM(p_tracking_code)));
    END set_public_tracking;

    PROCEDURE clear_tenant IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TENANT_ID');
    END clear_tenant;

    PROCEDURE clear_context IS
    BEGIN
        DBMS_SESSION.CLEAR_ALL_CONTEXT('DROPFLOW_CTX');
    END clear_context;

    FUNCTION tenant_rls_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2 IS
    BEGIN
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TENANT_ID') IS NULL THEN
            RETURN '1 = 0';
        END IF;
        RETURN 'tenant_id = SYS_CONTEXT(''DROPFLOW_CTX'', ''TENANT_ID'')';
    END tenant_rls_predicate;

    FUNCTION select_rls_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2 IS
    BEGIN
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TENANT_ID') IS NOT NULL THEN
            RETURN 'tenant_id = SYS_CONTEXT(''DROPFLOW_CTX'', ''TENANT_ID'')';
        END IF;
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TRACKING_CODE') IS NOT NULL THEN
            RETURN 'tracking_code = SYS_CONTEXT(''DROPFLOW_CTX'', ''TRACKING_CODE'')';
        END IF;
        RETURN '1 = 0';
    END select_rls_predicate;
END dropflow_tenant_ctx;
/

BEGIN
    DBMS_RLS.DROP_POLICY(
        object_schema => 'DROPFLOW',
        object_name   => 'ORDERS',
        policy_name   => 'DROPFLOW_ORDERS_TENANT_RLS'
    );

    DBMS_RLS.ADD_POLICY(
        object_schema   => 'DROPFLOW',
        object_name     => 'ORDERS',
        policy_name     => 'DROPFLOW_ORDERS_SELECT_RLS',
        function_schema => 'DROPFLOW',
        policy_function => 'DROPFLOW_TENANT_CTX.SELECT_RLS_PREDICATE',
        statement_types => 'SELECT'
    );

    DBMS_RLS.ADD_POLICY(
        object_schema   => 'DROPFLOW',
        object_name     => 'ORDERS',
        policy_name     => 'DROPFLOW_ORDERS_DML_RLS',
        function_schema => 'DROPFLOW',
        policy_function => 'DROPFLOW_TENANT_CTX.TENANT_RLS_PREDICATE',
        statement_types => 'INSERT,UPDATE,DELETE',
        update_check    => TRUE
    );
END;
/
