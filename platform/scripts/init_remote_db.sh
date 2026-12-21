#!/usr/bin/env bash
set -euo pipefail

# Idempotent initializer for a SEPARATE PostgreSQL 16 DB VM (VM-4).
# Requires PGADMIN_URI (postgres superuser or db owner) and PGMIGRATOR_URI (optional)
# passed via environment — NEVER hardcode or echo passwords.
#
# Example:
#   export PGADMIN_URI="postgresql://postgres@10.20.20.40:5432/ewp_db?sslmode=verify-full&sslrootcert=/etc/ewp/certs/ca.crt"
#   export PGPASSWORD="..."   # prompted or injected from Vault
#   ./platform/scripts/init_remote_db.sh

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
: "${PGADMIN_URI:?Set PGADMIN_URI pointing to the target PostgreSQL 16 DB VM}"

echo "[1/4] Applying roles (db/init/00_roles.sql)..."
psql -v ON_ERROR_STOP=1 "$PGADMIN_URI" -f "$ROOT/db/init/00_roles.sql"

echo "[2/4] Applying versioned migrations (0001..0004)..."
for mig in "$ROOT"/db/migrations/[0-9][0-9][0-9][0-9]_*.sql; do
  echo "  -> $(basename "$mig")"
  psql -v ON_ERROR_STOP=1 "$PGADMIN_URI" -f "$mig"
done

echo "[3/4] Running FORCE RLS and least-privilege verification (db/tests/verify_rls.sql)..."
psql -v ON_ERROR_STOP=1 "$PGADMIN_URI" -f "$ROOT/db/tests/verify_rls.sql"

echo "[4/4] Verifying applied schema migrations..."
psql -v ON_ERROR_STOP=1 "$PGADMIN_URI" -c "SELECT version, applied_at FROM core.schema_migrations ORDER BY version;"
echo "[OK] Remote DB VM initialized and verified."
