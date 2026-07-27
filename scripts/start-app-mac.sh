#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
cd "$ROOT"

export PATH="$HOME/.local/bin:$PATH"

printf '\n🔮 Oráculos com Keli Kali — iniciando Front + Backend\n\n'

create_venv() {
  rm -rf "$ROOT/.venv"
  if command -v uv >/dev/null 2>&1; then
    echo "→ Preparando Python 3.12 com uv..."
    uv python install 3.12 >/dev/null
    # --seed garante pip/setuptools/wheel dentro do ambiente.
    uv venv --python 3.12 --seed "$ROOT/.venv"
  elif command -v python3.12 >/dev/null 2>&1; then
    echo "→ Criando ambiente Python 3.12..."
    python3.12 -m venv "$ROOT/.venv"
  else
    echo "ERRO: Python 3.12/uv não encontrado."
    echo "Instale o uv com: curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
  fi
}

# 1) Python 3.12 / ambiente virtual
if [ -x "$ROOT/.venv/bin/python" ]; then
  PYVER="$("$ROOT/.venv/bin/python" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || true)"
else
  PYVER=""
fi

if [ "$PYVER" != "3.12" ]; then
  create_venv
fi

source "$ROOT/.venv/bin/activate"
echo "✓ $(python --version)"

# Ambientes criados por versões antigas do script com uv podem não ter pip.
if ! python -m pip --version >/dev/null 2>&1; then
  echo "→ Ambiente sem pip detectado; recriando corretamente..."
  deactivate 2>/dev/null || true
  create_venv
  source "$ROOT/.venv/bin/activate"
fi

# 2) Dependências
REQ_HASH_FILE="$ROOT/.venv/.requirements.sha256"
REQ_HASH="$(shasum -a 256 "$BACKEND/requirements.txt" | awk '{print $1}')"
OLD_HASH="$(cat "$REQ_HASH_FILE" 2>/dev/null || true)"
if [ "$REQ_HASH" != "$OLD_HASH" ]; then
  echo "→ Instalando/atualizando dependências..."
  python -m pip install --upgrade pip setuptools wheel
  python -m pip install -r "$BACKEND/requirements.txt"
  echo "$REQ_HASH" > "$REQ_HASH_FILE"
else
  echo "✓ Dependências já instaladas"
fi

# 3) Configuração local
if [ ! -f "$BACKEND/.env" ]; then
  cp "$BACKEND/.env.local.example" "$BACKEND/.env"
  echo "✓ .env local criado"
fi

# Corrige automaticamente CORS_ORIGINS caso um .env antigo esteja no formato CSV.
python - <<'PY'
from pathlib import Path
p = Path("backend/.env")
if p.exists():
    lines = p.read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines:
        if line.startswith("CORS_ORIGINS="):
            value = line.split("=", 1)[1].strip()
            if value and not value.startswith("["):
                items = [x.strip() for x in value.split(",") if x.strip()]
                line = "CORS_ORIGINS=" + __import__("json").dumps(items, ensure_ascii=False)
        elif line.startswith("TRUSTED_HOSTS="):
            value = line.split("=", 1)[1].strip()
            if value and not value.startswith("["):
                items = [x.strip() for x in value.split(",") if x.strip()]
                line = "TRUSTED_HOSTS=" + __import__("json").dumps(items, ensure_ascii=False)
        out.append(line)
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
PY

# 4) Banco e dados iniciais
cd "$BACKEND"
echo "→ Atualizando banco..."
python -m alembic upgrade head
python seed.py

# 5) Servidor + abertura automática do FRONT-END
URL="http://127.0.0.1:8000/app/"
HEALTH="http://127.0.0.1:8000/api/v1/health"

cleanup() {
  if [ -n "${SERVER_PID:-}" ]; then kill "$SERVER_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT INT TERM

echo "→ Iniciando API e aplicativo..."
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload &
SERVER_PID=$!

for i in $(seq 1 60); do
  if curl -fsS "$HEALTH" >/dev/null 2>&1; then
    echo "✓ Backend online"
    echo "✓ Abrindo o front-end: $URL"
    open "$URL" >/dev/null 2>&1 || true
    echo ""
    echo "Aplicativo: $URL"
    echo "API:        http://127.0.0.1:8000/api/v1"
    echo "Swagger:    http://127.0.0.1:8000/docs"
    echo ""
    echo "Para encerrar: Control + C"
    wait "$SERVER_PID"
    exit $?
  fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    echo "ERRO: o servidor encerrou antes de ficar disponível."
    wait "$SERVER_PID" || true
    exit 1
  fi
  sleep 0.5
done

echo "ERRO: o backend não respondeu dentro do tempo esperado."
exit 1
