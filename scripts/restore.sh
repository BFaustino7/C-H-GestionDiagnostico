#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ $# -ne 1 ]]; then
    echo "Uso: $0 backups/gestion_YYYYMMDD_HHMMSS.dump" >&2
    exit 1
fi

DB_FILE="$1"
if [[ ! -f "$DB_FILE" ]]; then
    echo "No existe el archivo: $DB_FILE" >&2
    exit 1
fi

ENV_FILE="${ENV_FILE:-.env}"
if [[ -f "$ENV_FILE" ]]; then
    set -a
    # shellcheck disable=SC1090
    . "$ENV_FILE"
    set +a
fi

: "${POSTGRES_DB:?POSTGRES_DB no está definido}"
: "${POSTGRES_USER:?POSTGRES_USER no está definido}"

echo "ATENCIÓN: esto reemplaza la base '$POSTGRES_DB'."
echo "El sitio web se detiene durante el restore."
read -r -p "¿Continuar? [y/N] " answer
case "$answer" in
    y|Y|yes|YES) ;;
    *) echo "Cancelado."; exit 1 ;;
esac

docker compose stop web
trap 'docker compose start web >/dev/null 2>&1 || true' EXIT

docker compose exec -T db pg_restore \
    -U "$POSTGRES_USER" \
    -d "$POSTGRES_DB" \
    --clean \
    --if-exists \
    --no-owner \
    --no-acl < "$DB_FILE"

echo "Restore de base completado."
echo "Si también necesitás las fotos:"
echo "  docker compose exec -T web tar -xzf - -C /app/media < backups/media_YYYYMMDD_HHMMSS.tar.gz"
