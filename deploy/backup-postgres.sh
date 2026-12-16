#!/usr/bin/env bash
# Daily backup of both databases on the Postgres server: the app (fitness_db) and Keycloak
# (users, passwords, realm settings). Run from cron on the host, for example:
#
#   15 2 * * * /opt/fitness/deploy/backup-postgres.sh >> /var/log/fitness-backup.log 2>&1
#
# Restore one dump with:
#   docker compose -f docker-compose.prod.yml exec -T postgres \
#     pg_restore -U "$POSTGRES_USER" -d <database> --clean --if-exists < <file>.dump
#
# Copy BACKUP_DIR off the server too (rsync, rclone, object storage): a backup on the same
# disk does not survive losing the server.
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/fitness}"
KEEP_DAYS="${KEEP_DAYS:-14}"
COMPOSE=(docker compose -f "$APP_DIR/docker-compose.prod.yml" --project-directory "$APP_DIR")

set -a
# shellcheck source=/dev/null
source "$APP_DIR/.env"
set +a
mkdir -p "$BACKUP_DIR"
stamp="$(date +%Y%m%d-%H%M%S)"

for db in "${POSTGRES_DB:-fitness_db}" keycloak; do
    out="$BACKUP_DIR/${db}-${stamp}.dump"
    "${COMPOSE[@]}" exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$db" --format=custom > "$out.partial"
    mv "$out.partial" "$out"
    echo "$(date -Is) backed up $db -> $out ($(du -h "$out" | cut -f1))"
done

find "$BACKUP_DIR" -name '*.dump' -mtime +"$KEEP_DAYS" -delete
