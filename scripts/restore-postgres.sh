#!/usr/bin/env sh
set -eu
if [ "$#" -ne 1 ]; then
  echo "Uso: ./scripts/restore-postgres.sh backups/arquivo.sql.gz"
  exit 1
fi
FILE="$1"
[ -f "$FILE" ] || { echo "Arquivo não encontrado: $FILE"; exit 1; }
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/docker-compose.yml}"
echo "ATENÇÃO: os dados atuais serão substituídos."
printf 'Digite RESTAURAR para continuar: '
read answer
[ "$answer" = "RESTAURAR" ] || exit 1
docker compose -f "$COMPOSE_FILE" exec -T db sh -c 'dropdb -U "$POSTGRES_USER" --if-exists "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
gzip -dc "$FILE" | docker compose -f "$COMPOSE_FILE" exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
echo "Restauração concluída."
