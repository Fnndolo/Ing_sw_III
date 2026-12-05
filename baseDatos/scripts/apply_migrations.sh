#!/bin/bash
# =============================================================================
# DropFlow — Idempotent migration runner for Oracle 21c XE (container startup hook)
#
# Mounted at /opt/oracle/scripts/startup/ by docker-compose.yml. The official
# express:21.3.0-xe image ships a PREBUILT database, so /opt/oracle/scripts/setup
# never runs; startup scripts run on EVERY start. This runner therefore applies
# each script at most once, recording it in DROPFLOW.SCHEMA_MIGRATIONS.
#
# The image SOURCES .sh startup scripts (". file"), so this file must never call
# `exit`: it only defines a function, runs it and cleans up after itself.
#
# 002_performance_indexes.sql is intentionally NOT listed: US-09 measures
# EXPLAIN PLAN before and after the indexes (see docs/oracle-integration.md).
# =============================================================================

dropflow_apply_migrations() {
    local sql_root="${DROPFLOW_SQL_ROOT:-/opt/dropflow/baseDatos}"
    local sqlplus_bin="${ORACLE_HOME}/bin/sqlplus"
    local scripts=(
        "migrations/001_create_multitenant_schema.sql"
        "migrations/003_delivery_proofs.sql"
        "migrations/004_public_tracking_vpd.sql"
        "seeds/dev_tenants.sql"
        "migrations/005_users_events_assignment.sql"
        "seeds/dev_users.sql"
    )
    # NOTE: the oracle-xe healthcheck in docker-compose.yml waits for the LAST script of
    # this list; update it when you append a new one.
    local script name applied

    echo "[dropflow-migrations] Ensuring application user and migration history table..."
    "$sqlplus_bin" -s "/ as sysdba" <<EOF
WHENEVER SQLERROR EXIT FAILURE
@${sql_root}/init/01_init_dropflow.sql
ALTER SESSION SET CONTAINER = XEPDB1;
DECLARE
    v_exists NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_exists
      FROM dba_tables
     WHERE owner = 'DROPFLOW' AND table_name = 'SCHEMA_MIGRATIONS';
    IF v_exists = 0 THEN
        EXECUTE IMMEDIATE 'CREATE TABLE dropflow.schema_migrations ('
            || 'script VARCHAR2(200) PRIMARY KEY, '
            || 'applied_at TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL)';
    END IF;
END;
/
EXIT SUCCESS
EOF
    if [ $? -ne 0 ]; then
        echo "[dropflow-migrations] ERROR: bootstrap failed; no migrations applied."
        return 1
    fi

    for script in "${scripts[@]}"; do
        name="$(basename "$script")"
        applied="$("$sqlplus_bin" -s "/ as sysdba" <<EOF | grep -o 'APPLIED=[0-9]*'
SET HEADING OFF FEEDBACK OFF PAGESIZE 0
ALTER SESSION SET CONTAINER = XEPDB1;
SELECT 'APPLIED=' || COUNT(*) FROM dropflow.schema_migrations WHERE script = '${name}';
EXIT
EOF
)"
        if [ "$applied" = "APPLIED=1" ]; then
            echo "[dropflow-migrations] skip  ${name} (already applied)"
            continue
        fi
        if [ "$applied" != "APPLIED=0" ]; then
            echo "[dropflow-migrations] ERROR: could not read migration history for ${name}."
            return 1
        fi

        echo "[dropflow-migrations] apply ${name}"
        "$sqlplus_bin" -s "/ as sysdba" <<EOF
WHENEVER SQLERROR EXIT FAILURE
WHENEVER OSERROR EXIT FAILURE
@${sql_root}/${script}
ALTER SESSION SET CONTAINER = XEPDB1;
INSERT INTO dropflow.schema_migrations (script) VALUES ('${name}');
COMMIT;
EXIT SUCCESS
EOF
        if [ $? -ne 0 ]; then
            echo "[dropflow-migrations] ERROR: ${name} failed; later migrations were not applied."
            echo "[dropflow-migrations] Fix the script and recreate the database: docker compose down -v"
            return 1
        fi
    done

    echo "[dropflow-migrations] Database schema is up to date."
}

dropflow_apply_migrations
unset -f dropflow_apply_migrations
