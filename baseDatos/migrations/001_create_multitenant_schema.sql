-- =============================================================================
-- DropFlow — Migration 001: Multitenant Schema & Row-Level Security (Oracle 21c XE)
-- Target PDB: XEPDB1 | Schema: DROPFLOW
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;

CREATE TABLE dropflow.tenants (
    tenant_id      VARCHAR2(50)   PRIMARY KEY,
    business_name  VARCHAR2(150)  NOT NULL,
    contact_email  VARCHAR2(150)  NOT NULL,
    is_active      NUMBER(1)      DEFAULT 1 NOT NULL CHECK (is_active IN (0, 1)),
    created_at     TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL
);

CREATE TABLE dropflow.orders (
    id                   VARCHAR2(36)   PRIMARY KEY,
    tenant_id            VARCHAR2(50)   NOT NULL,
    tracking_code        VARCHAR2(20)   NOT NULL,
    status               VARCHAR2(20)   DEFAULT 'CREATED' NOT NULL,
    recipient_name       VARCHAR2(120)  NOT NULL,
    recipient_phone      VARCHAR2(30)   NOT NULL,
    recipient_email      VARCHAR2(120),
    street               VARCHAR2(200)  NOT NULL,
    city                 VARCHAR2(80)   NOT NULL,
    neighborhood         VARCHAR2(80)   DEFAULT '',
    reference            VARCHAR2(200)  DEFAULT '',
    package_description  VARCHAR2(250)  NOT NULL,
    weight_kg            NUMBER(6,2)    DEFAULT 1.00 NOT NULL CHECK (weight_kg > 0 AND weight_kg <= 100),
    created_at           TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
    updated_at           TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_orders_tenant FOREIGN KEY (tenant_id) REFERENCES dropflow.tenants (tenant_id),
    CONSTRAINT uq_orders_tracking_code UNIQUE (tracking_code),
    CONSTRAINT chk_orders_status CHECK (status IN ('CREATED', 'IN_TRANSIT', 'DELIVERED', 'CANCELLED'))
);

-- =============================================================================
-- Virtual Private Database (VPD / Row-Level Security) for Tenant Isolation
-- =============================================================================
CREATE OR REPLACE CONTEXT dropflow_ctx USING dropflow.dropflow_tenant_ctx;

CREATE OR REPLACE PACKAGE dropflow.dropflow_tenant_ctx AS
    PROCEDURE set_tenant(p_tenant_id IN VARCHAR2);
    PROCEDURE clear_tenant;
    FUNCTION tenant_rls_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2;
END dropflow_tenant_ctx;
/

CREATE OR REPLACE PACKAGE BODY dropflow.dropflow_tenant_ctx AS
    PROCEDURE set_tenant(p_tenant_id IN VARCHAR2) IS
    BEGIN
        DBMS_SESSION.SET_CONTEXT('DROPFLOW_CTX', 'TENANT_ID', LOWER(TRIM(p_tenant_id)));
    END set_tenant;

    PROCEDURE clear_tenant IS
    BEGIN
        DBMS_SESSION.CLEAR_CONTEXT('DROPFLOW_CTX', NULL, 'TENANT_ID');
    END clear_tenant;

    FUNCTION tenant_rls_predicate(
        p_schema IN VARCHAR2,
        p_object IN VARCHAR2
    ) RETURN VARCHAR2 IS
        v_tenant VARCHAR2(50);
    BEGIN
        v_tenant := SYS_CONTEXT('DROPFLOW_CTX', 'TENANT_ID');
        IF v_tenant IS NULL THEN
            RETURN '1 = 0';
        END IF;
        RETURN 'tenant_id = SYS_CONTEXT(''DROPFLOW_CTX'', ''TENANT_ID'')';
    END tenant_rls_predicate;
END dropflow_tenant_ctx;
/

BEGIN
    DBMS_RLS.ADD_POLICY(
        object_schema   => 'DROPFLOW',
        object_name     => 'ORDERS',
        policy_name     => 'DROPFLOW_ORDERS_TENANT_RLS',
        function_schema => 'DROPFLOW',
        policy_function => 'DROPFLOW_TENANT_CTX.TENANT_RLS_PREDICATE',
        statement_types => 'SELECT,INSERT,UPDATE,DELETE',
        update_check    => TRUE
    );
END;
/
