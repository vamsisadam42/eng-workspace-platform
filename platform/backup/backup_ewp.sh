#!/usr/bin/env bash
set -euo pipefail

# Creates a compressed, checksummed PostgreSQL backup of ewp_db inside platform/backup/.
# Never prints passwords or dumps .env contents.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
OUT_DIR="$SCRIPT_DIR/archives"
mkdir -p "$OUT_DIR"
chmod 700 "$OUT_DIR"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="$OUT_DIR/ewp_db_${STAMP}.sql.gz"
SHA_FILE="${OUT_FILE}.sha256"

DB_NAME="$(grep -E '^EWP_DB_NAME=' "$ROOT/.env" | cut -d= -f2- || echo "ewp_db")"
DB_NAME="${DB_NAME:-ewp_db}"

docker exec ewp-local-postgres-1 pg_dump -U postgres -d "$DB_NAME" --no-owner --clean --if-exists | gzip -9 > "$OUT_FILE"
chmod 600 "$OUT_FILE"
sha256sum "$OUT_FILE" > "$SHA_FILE"
chmod 600 "$SHA_FILE"

# Keep most recent 10 backups
ls -1t "$OUT_DIR"/ewp_db_*.sql.gz 2>/dev/null | tail -n +11 | while read -r old; do
  rm -f "$old" "${old}.sha256"
done

echo "[OK] Backup written: $OUT_FILE ($(du -h "$OUT_FILE" | cut -f1))"
echo "[OK] Checksum: $(cat "$SHA_FILE")"
