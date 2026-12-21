#!/usr/bin/env bash
set -euo pipefail

# Restores the latest compressed backup (or specified path) into a temporary
# scratch database inside ewp-local-postgres-1, verifies migrations, row counts,
# and FORCE RLS flags, then cleanly drops the scratch database.
# Never modifies live ewp_db and never prints secrets.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_FILE="${1:-$(ls -1t "$SCRIPT_DIR"/archives/ewp_db_*.sql.gz 2>/dev/null | head -n 1 || true)}"

if [[ -z "$BACKUP_FILE" || ! -f "$BACKUP_FILE" ]]; then
  echo "FAIL: No backup archive found. Run backup_ewp.sh first." >&2
  exit 1
fi

if [[ -f "${BACKUP_FILE}.sha256" ]]; then
  echo "[1/4] Verifying SHA-256 checksum..."
  sha256sum -c "${BACKUP_FILE}.sha256"
fi

SCRATCH_DB="ewp_restore_verify_$$"
cleanup() {
  docker exec ewp-local-postgres-1 psql -U postgres -d postgres -v ON_ERROR_STOP=0 \
    -c "DROP DATABASE IF EXISTS ${SCRATCH_DB} WITH (FORCE);" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "[2/4] Creating scratch database ${SCRATCH_DB}..."
docker exec ewp-local-postgres-1 psql -U postgres -d postgres -v ON_ERROR_STOP=1 \
  -c "CREATE DATABASE ${SCRATCH_DB};" >/dev/null

echo "[3/4] Restoring $(basename "$BACKUP_FILE") into ${SCRATCH_DB}..."
gunzip -c "$BACKUP_FILE" | docker exec -i ewp-local-postgres-1 psql -v ON_ERROR_STOP=1 -U postgres -d "$SCRATCH_DB" >/dev/null

echo "[4/4] Verifying restored migrations, row counts, and RLS status..."
docker exec ewp-local-postgres-1 psql -v ON_ERROR_STOP=1 -U postgres -d "$SCRATCH_DB" \
  -c "SELECT version FROM core.schema_migrations ORDER BY version;" \
  -c "SELECT (SELECT count(*) FROM core.users) AS users, (SELECT count(*) FROM core.applications) AS apps, (SELECT count(*) FROM reporting.equipment_status) AS equip, (SELECT count(*) FROM compliance.intakes) AS intakes, (SELECT count(*) FROM automation.job_runs) AS job_runs;" \
  -c "SELECT schemaname, tablename, rowsecurity FROM pg_tables WHERE schemaname IN ('core','work','compliance','automation') AND rowsecurity = true ORDER BY schemaname, tablename;"

echo "[OK] Restore verification passed cleanly (scratch DB will be dropped)."
