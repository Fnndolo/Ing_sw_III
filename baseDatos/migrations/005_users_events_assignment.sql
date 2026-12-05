-- =============================================================================
-- DropFlow — Migration 005: user accounts, courier assignment and order timeline
-- Target PDB: XEPDB1 | Schema: DROPFLOW
--
-- * dropflow.users         : merchant admins and couriers (e-mail unique platform-wide).
-- * orders.assigned_courier_id -> users.id (courier in charge of the package).
-- * dropflow.order_events  : append-only audit trail (created, assigned, in transit,
--                            delivered, cancelled, OTP issued).
--
-- VPD/RLS (package dropflow_tenant_ctx, recreated with everything from 004):
--   users        SELECT : tenant_id = TENANT_ID, or (login only) email = LOGIN_EMAIL
--                DML    : tenant_id = TENANT_ID (update_check)
--   order_events SELECT : tenant_id = TENANT_ID, or (public tracking) the events of the
--                         order whose tracking_code = TRACKING_CODE
--                DML    : tenant_id = TENANT_ID (update_check)
-- set_tenant, set_public_tracking and set_login_email are mutually exclusive.
-- Foreign keys are enforced by Oracle regardless of VPD.
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;

CREATE TABLE dropflow.users (
    id             VARCHAR2(36)   PRIMARY KEY,
    tenant_id      VARCHAR2(50)   NOT NULL,
    email          VARCHAR2(150)  NOT NULL,
    full_name      VARCHAR2(120)  NOT NULL,
    phone          VARCHAR2(30),
    role           VARCHAR2(20)   NOT NULL,
    password_hash  VARCHAR2(255)  NOT NULL,
    is_active      NUMBER(1)      DEFAULT 1 NOT NULL,
    created_at     TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_users_tenant FOREIGN KEY (tenant_id) REFERENCES dropflow.tenants (tenant_id),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT chk_users_email_lower CHECK (email = LOWER(email)),
    CONSTRAINT chk_users_role CHECK (role IN ('ADMIN', 'COURIER')),
    CONSTRAINT chk_users_active CHECK (is_active IN (0, 1))
);

CREATE INDEX dropflow.idx_users_tenant_role ON dropflow.users (tenant_id, role);

ALTER TABLE dropflow.orders ADD (
    assigned_courier_id  VARCHAR2(36),
    CONSTRAINT fk_orders_courier FOREIGN KEY (assigned_courier_id)
        REFERENCES dropflow.users (id)
);

CREATE INDEX dropflow.idx_orders_tenant_courier
    ON dropflow.orders (tenant_id, assigned_courier_id);

CREATE TABLE dropflow.order_events (
    id           VARCHAR2(36)   PRIMARY KEY,
    order_id     VARCHAR2(36)   NOT NULL,
    tenant_id    VARCHAR2(50)   NOT NULL,
    event_type   VARCHAR2(20)   NOT NULL,
    actor        VARCHAR2(120),
    detail       VARCHAR2(300),
    occurred_at  TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_order_events_order FOREIGN KEY (order_id)
        REFERENCES dropflow.orders (id) ON DELETE CASCADE,
    CONSTRAINT fk_order_events_tenant FOREIGN KEY (tenant_id)
        REFERENCES dropflow.tenants (tenant_id),
    CONSTRAINT chk_order_events_type CHECK (event_type IN (
        'CREATED', 'ASSIGNED', 'IN_TRANSIT', 'DELIVERED', 'CANCELLED', 'OTP_ISSUED'
    ))
);

CREATE INDEX dropflow.idx_order_events_order ON dropflow.order_events (order_id, occurred_at);

-- -----------------------------------------------------------------------------
-- Application context package (adds LOGIN_EMAIL and the predicates of the new tables)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE PACKAGE dropflow.dropflow_tenant_ctx AS
    PROCEDURE set_tenant(p_tenant_id IN VARCHAR2);
    PROCEDURE set_public_tracking(p_tracking_code IN VARCHAR2);
    PROCEDURE set_login_email(p_email IN VARCHAR2);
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
    FUNCTION users_select_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2;
    FUNCTION events_select_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2;
END dropflow_tenant_ctx;
/

CREATE OR REPLACE PACKAGE BODY dropflow.dropflow_tenant_ctx AS
    c_tenant_predicate CONSTANT VARCHAR2(100) :=
        'tenant_id = SYS_CONTEXT(''DROPFLOW_CTX'', ''TENANT_ID'')';

    PROCEDURE set_tenant(p_tenant_id IN VARCHAR2) IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TRACKING_CODE');
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'LOGIN_EMAIL');
        DBMS_SESSION.SET_CONTEXT('DROPFLOW_CTX', 'TENANT_ID', LOWER(TRIM(p_tenant_id)));
    END set_tenant;

    PROCEDURE set_public_tracking(p_tracking_code IN VARCHAR2) IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TENANT_ID');
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'LOGIN_EMAIL');
        DBMS_SESSION.SET_CONTEXT('DROPFLOW_CTX', 'TRACKING_CODE', UPPER(TRIM(p_tracking_code)));
    END set_public_tracking;

    PROCEDURE set_login_email(p_email IN VARCHAR2) IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TENANT_ID');
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TRACKING_CODE');
        DBMS_SESSION.SET_CONTEXT('DROPFLOW_CTX', 'LOGIN_EMAIL', LOWER(TRIM(p_email)));
    END set_login_email;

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
        RETURN c_tenant_predicate;
    END tenant_rls_predicate;

    FUNCTION select_rls_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2 IS
    BEGIN
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TENANT_ID') IS NOT NULL THEN
            RETURN c_tenant_predicate;
        END IF;
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TRACKING_CODE') IS NOT NULL THEN
            RETURN 'tracking_code = SYS_CONTEXT(''DROPFLOW_CTX'', ''TRACKING_CODE'')';
        END IF;
        RETURN '1 = 0';
    END select_rls_predicate;

    FUNCTION users_select_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2 IS
    BEGIN
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TENANT_ID') IS NOT NULL THEN
            RETURN c_tenant_predicate;
        END IF;
        IF SYS_CONTEXT('DROPFLOW_CTX', 'LOGIN_EMAIL') IS NOT NULL THEN
            RETURN 'email = SYS_CONTEXT(''DROPFLOW_CTX'', ''LOGIN_EMAIL'')';
        END IF;
        RETURN '1 = 0';
    END users_select_predicate;

    FUNCTION events_select_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2 IS
    BEGIN
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TENANT_ID') IS NOT NULL THEN
            RETURN c_tenant_predicate;
        END IF;
        IF SYS_CONTEXT('DROPFLOW_CTX', 'TRACKING_CODE') IS NOT NULL THEN
            RETURN 'order_id IN (SELECT o.id FROM dropflow.orders o '
                || 'WHERE o.tracking_code = SYS_CONTEXT(''DROPFLOW_CTX'', ''TRACKING_CODE''))';
        END IF;
        RETURN '1 = 0';
    END events_select_predicate;
END dropflow_tenant_ctx;
/

BEGIN
    DBMS_RLS.ADD_POLICY(
        object_schema   => 'DROPFLOW',
        object_name     => 'USERS',
        policy_name     => 'DROPFLOW_USERS_SELECT_RLS',
        function_schema => 'DROPFLOW',
        policy_function => 'DROPFLOW_TENANT_CTX.USERS_SELECT_PREDICATE',
        statement_types => 'SELECT'
    );

    DBMS_RLS.ADD_POLICY(
        object_schema   => 'DROPFLOW',
        object_name     => 'USERS',
        policy_name     => 'DROPFLOW_USERS_DML_RLS',
        function_schema => 'DROPFLOW',
        policy_function => 'DROPFLOW_TENANT_CTX.TENANT_RLS_PREDICATE',
        statement_types => 'INSERT,UPDATE,DELETE',
        update_check    => TRUE
    );

    DBMS_RLS.ADD_POLICY(
        object_schema   => 'DROPFLOW',
        object_name     => 'ORDER_EVENTS',
        policy_name     => 'DROPFLOW_EVENTS_SELECT_RLS',
        function_schema => 'DROPFLOW',
        policy_function => 'DROPFLOW_TENANT_CTX.EVENTS_SELECT_PREDICATE',
        statement_types => 'SELECT'
    );

    DBMS_RLS.ADD_POLICY(
        object_schema   => 'DROPFLOW',
        object_name     => 'ORDER_EVENTS',
        policy_name     => 'DROPFLOW_EVENTS_DML_RLS',
        function_schema => 'DROPFLOW',
        policy_function => 'DROPFLOW_TENANT_CTX.TENANT_RLS_PREDICATE',
        statement_types => 'INSERT,UPDATE,DELETE',
        update_check    => TRUE
    );
END;
/

-- -----------------------------------------------------------------------------
-- Backfill: orders created before this migration get a timeline from what is known.
-- Runs as SYS (exempt from VPD). Ids follow the UUID text layout of the application.
-- UNISTR returns NVARCHAR2: TO_CHAR converts it to the database character set
-- (mixing both types in one CASE raises ORA-12704).
-- -----------------------------------------------------------------------------
INSERT INTO dropflow.order_events (id, order_id, tenant_id, event_type, actor, detail, occurred_at)
SELECT LOWER(REGEXP_REPLACE(RAWTOHEX(SYS_GUID()),
                            '(.{8})(.{4})(.{4})(.{4})(.{12})', '\1-\2-\3-\4-\5')),
       o.id, o.tenant_id, e.event_type, NULL,
       CASE
           WHEN e.event_type = 'DELIVERED' AND o.delivery_method = 'SIGNATURE' THEN 'Firma digital'
           WHEN e.event_type = 'DELIVERED' AND o.delivery_method = 'OTP' THEN TO_CHAR(UNISTR('C\00f3digo OTP'))
       END,
       CASE e.event_type
           WHEN 'CREATED' THEN o.created_at
           WHEN 'DELIVERED' THEN NVL(o.delivered_at, o.updated_at)
           ELSE o.updated_at
       END
  FROM dropflow.orders o
  JOIN (
        SELECT 'CREATED' AS event_type FROM dual
        UNION ALL SELECT 'IN_TRANSIT' FROM dual
        UNION ALL SELECT 'DELIVERED' FROM dual
        UNION ALL SELECT 'CANCELLED' FROM dual
       ) e
    ON e.event_type = 'CREATED'
    OR (e.event_type = 'IN_TRANSIT' AND o.status = 'IN_TRANSIT')
    OR (e.event_type = 'DELIVERED' AND o.status = 'DELIVERED')
    OR (e.event_type = 'CANCELLED' AND o.status = 'CANCELLED');

COMMIT;
