#!/usr/bin/env bash
# Automatically apply DropFlow SQL migrations on Oracle 21c XE startup (XEPDB1)
set -euo pipefail

ORACLE_PWD="${ORACLE_PWD:-DropFlowLocal2026!}"
MIGRATIONS_DIR="/opt/oracle/migrations"

if [ ! -d "${MIGRATIONS_DIR}" ]; then
  echo "[oracle-init] No migrations directory mounted at ${MIGRATIONS_DIR}; skipping."
  exit 0
fi

# Check if DROPFLOW.ORDERS already exists so restarts remain idempotent
TABLE_EXISTS="$(
  sqlplus -s "system/${ORACLE_PWD}@//localhost:1521/XEPDB1" <<'SQL'
SET HEADING OFF FEEDBACK OFF PAGESIZE 0
SELECT COUNT(*) FROM all_tables WHERE owner = 'DROPFLOW' AND table_name = 'ORDERS';
EXIT;
SQL
)"

if [ "$(echo "${TABLE_EXISTS}" | tr -d '[:space:]')" = "1" ]; then
  echo "[oracle-init] DropFlow schema already initialized in XEPDB1."
  exit 0
fi

echo "[oracle-init] Applying DropFlow multitenant migrations in XEPDB1..."
for sql_file in \
  "${MIGRATIONS_DIR}/001_create_multitenant_schema.sql" \
  "${MIGRATIONS_DIR}/003_delivery_proofs.sql" \
  "${MIGRATIONS_DIR}/002_performance_indexes.sql" \
  "${MIGRATIONS_DIR}/004_seed_tenants.sql"
do
  if [ -f "${sql_file}" ]; then
    echo "[oracle-init] Running $(basename "${sql_file}")..."
    sqlplus -s "system/${ORACLE_PWD}@//localhost:1521/XEPDB1" @"${sql_file}" </dev/null
  fi
done

echo "[oracle-init] DropFlow Oracle 21c XE initialization completed."
