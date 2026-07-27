#!/usr/bin/env sh
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
mkdir -p "$ROOT/backups"
STAMP="$(date +%Y%m%d-%H%M%S)"
FILE="$ROOT/backups/oraculos-$STAMP.sql.gz"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/docker-compose.yml}"
docker compose -f "$COMPOSE_FILE" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$FILE"
find "$ROOT/backups" -type f -name 'oraculos-*.sql.gz' -mtime +14 -delete
printf 'Backup criado: %s\n' "$FILE"
