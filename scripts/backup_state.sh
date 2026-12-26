#!/usr/bin/env bash
set -euo pipefail

# Back up Demochessy's persistent state.json from the production Compose stack.
# Usage (cron example, hourly):
#   0 * * * * /opt/demochessy/scripts/backup_state.sh >> /var/log/demochessy-backup.log 2>&1

BACKUP_DIR="${BACKUP_DIR:-./backups}"
KEEP_COUNT="${KEEP_COUNT:-14}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"

mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="${BACKUP_DIR}/state-${STAMP}.json"

docker compose -f "$COMPOSE_FILE" cp backend:/app/data/state.json "$DEST"
echo "[backup] saved ${DEST}"

# Retain only the newest KEEP_COUNT backups.
ls -1t "${BACKUP_DIR}"/state-*.json 2>/dev/null | tail -n +"$((KEEP_COUNT + 1))" | xargs -r rm -f
