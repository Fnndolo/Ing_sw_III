#!/usr/bin/env bash
# Automated Oracle 21c XE Data Pump backup script for DropFlow (US-15)
set -euo pipefail

CONTAINER_NAME="${ORACLE_CONTAINER:-dropflow-prod-oracle}"
ORACLE_USER="${ORACLE_BACKUP_USER:-system}"
ORACLE_PASSWORD="${ORACLE_PWD:?ORACLE_PWD environment variable is required}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-7}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
DUMP_FILE="dropflow_${TIMESTAMP}.dmp"
LOG_FILE="dropflow_${TIMESTAMP}.log"

echo "[backup] Starting Oracle Data Pump export (${DUMP_FILE})..."
docker exec "${CONTAINER_NAME}" expdp \
  "${ORACLE_USER}/${ORACLE_PASSWORD}@//localhost:1521/XEPDB1" \
  schemas=DROPFLOW \
  directory=DATA_PUMP_DIR \
  dumpfile="${DUMP_FILE}" \
  logfile="${LOG_FILE}" \
  compression=ALL

echo "[backup] Pruning backups older than ${RETENTION_DAYS} days..."
docker exec "${CONTAINER_NAME}" find /opt/oracle/admin/XE/dpdump -type f -name "dropflow_*.dmp" -mtime "+${RETENTION_DAYS}" -delete

echo "[backup] Backup completed successfully: ${DUMP_FILE}"
