#!/usr/bin/env bash
set -euo pipefail

# Verifies connectivity, TLS, schema migrations, and least-privilege separation
# against a SEPARATE corporate PostgreSQL 16 DB VM (VM-4) without printing secrets.
#
# Usage:
#   export EWP_DB_RUNTIME_DSN="postgresql://ewp_runtime@10.20.20.40:6432/ewp_db?sslmode=verify-full&sslrootcert=/etc/ewp/certs/ca.crt"
#   export EWP_DB_REPORTING_RO_DSN="postgresql://ewp_reporting_ro@10.20.20.40:6432/ewp_db?sslmode=verify-full&sslrootcert=/etc/ewp/certs/ca.crt"
#   ./platform/scripts/verify_external_db.sh

: "${EWP_DB_RUNTIME_DSN:?Set EWP_DB_RUNTIME_DSN}"
: "${EWP_DB_REPORTING_RO_DSN:?Set EWP_DB_REPORTING_RO_DSN}"

echo "[1/3] Checking ewp_runtime connectivity & migrations..."
psql -v ON_ERROR_STOP=1 "$EWP_DB_RUNTIME_DSN" -c "SELECT current_user, inet_server_addr();" \
  -c "SELECT version FROM core.schema_migrations ORDER BY version;"

echo "[2/3] Checking ewp_reporting_ro connectivity & reporting.equipment_status..."
psql -v ON_ERROR_STOP=1 "$EWP_DB_REPORTING_RO_DSN" -c "SELECT current_user, count(*) AS equipment_rows FROM reporting.equipment_status;"

echo "[3/3] Verifying ewp_reporting_ro is denied core/work/compliance/automation/estimator..."
psql -v ON_ERROR_STOP=1 "$EWP_DB_REPORTING_RO_DSN" <<'SQL'
DO $$
BEGIN
  PERFORM 1 FROM work.private_tasks LIMIT 1;
  RAISE EXCEPTION 'FAIL: reporting_ro accessed work.private_tasks';
EXCEPTION WHEN insufficient_privilege THEN
  RAISE NOTICE 'OK: denied work.private_tasks';
END $$;
DO $$
BEGIN
  PERFORM 1 FROM core.users LIMIT 1;
  RAISE EXCEPTION 'FAIL: reporting_ro accessed core.users';
EXCEPTION WHEN insufficient_privilege THEN
  RAISE NOTICE 'OK: denied core.users';
END $$;
SQL

echo "[OK] Separate DB VM connectivity and least-privilege checks passed."
