#!/usr/bin/env bash
set -euo pipefail

# Installs (or prints with --dry-run) a daily cron job for compressed checksummed EWP DB backups.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_SCRIPT="$SCRIPT_DIR/backup_ewp.sh"
LOG_FILE="$SCRIPT_DIR/backup_cron.log"
CRON_LINE="30 2 * * * $BACKUP_SCRIPT >> $LOG_FILE 2>&1"

if [[ "${1:-}" == "--dry-run" || -z "${1:-}" ]]; then
  echo "Dry run (pass --install to write to current user's crontab):"
  echo "  $CRON_LINE"
  exit 0
fi

if [[ "${1:-}" == "--install" ]]; then
  (crontab -l 2>/dev/null | grep -Fv "$BACKUP_SCRIPT" || true; echo "$CRON_LINE") | crontab -
  echo "[OK] Installed daily backup cron job:"
  crontab -l | grep -F "$BACKUP_SCRIPT"
  exit 0
fi

echo "Usage: $0 [--dry-run|--install]" >&2
exit 1
