#!/usr/bin/env sh
set -eu

echo "[Keli Kali] Aplicando migrations..."
alembic upgrade head

echo "[Keli Kali] Inserindo dados iniciais..."
python seed.py

echo "[Keli Kali] Iniciando API..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
