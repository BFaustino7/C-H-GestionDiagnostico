#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ENV_FILE="${ENV_FILE:-.env}"
if [[ -f "$ENV_FILE" ]]; then
    set -a
    # shellcheck disable=SC1090
    . "$ENV_FILE"
    set +a
fi

: "${POSTGRES_DB:?POSTGRES_DB no está definido}"
: "${POSTGRES_USER:?POSTGRES_USER no está definido}"

BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
STAMP="$(date +%Y%m%d_%H%M%S)"
DB_FILE="$BACKUP_DIR/gestion_${STAMP}.dump"
MEDIA_FILE="$BACKUP_DIR/media_${STAMP}.tar.gz"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR" 2>/dev/null || true

cleanup() {
    rm -f "$DB_FILE.part" "$MEDIA_FILE.part"
}
trap cleanup EXIT

echo "Backup de base..."
docker compose exec -T db pg_dump \
    -U "$POSTGRES_USER" \
    -d "$POSTGRES_DB" \
    --format=custom \
    --no-owner \
    --no-acl > "$DB_FILE.part"
mv "$DB_FILE.part" "$DB_FILE"

echo "Backup de media..."
docker compose exec -T web tar -czf - -C /app/media . > "$MEDIA_FILE.part"
mv "$MEDIA_FILE.part" "$MEDIA_FILE"

chmod 600 "$DB_FILE" "$MEDIA_FILE"

echo "Rotando backups con más de ${RETENTION_DAYS} días..."
find "$BACKUP_DIR" -type f \
    \( -name 'gestion_*.dump' -o -name 'media_*.tar.gz' \) \
    -mtime +"$RETENTION_DAYS" -delete

if [[ -n "${RCLONE_REMOTE:-}" ]]; then
    if command -v rclone >/dev/null 2>&1; then
        echo "Subiendo a ${RCLONE_REMOTE}..."
        rclone copy "$DB_FILE" "$RCLONE_REMOTE"
        rclone copy "$MEDIA_FILE" "$RCLONE_REMOTE"
    else
        echo "ADVERTENCIA: RCLONE_REMOTE está definido pero rclone no está instalado." >&2
    fi
fi

echo "OK: $DB_FILE"
echo "OK: $MEDIA_FILE"
