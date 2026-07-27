# Backend Oráculos com Keli Kali v2

API FastAPI modular com PostgreSQL, Redis, Alembic, JWT, RBAC, outbox/worker, S3/R2, SMTP, Mercado Pago, LiveKit, OpenAI, Firebase, Meta Cloud API, auditoria e LGPD.

## Executar somente o backend com infraestrutura local

```bash
docker compose up --build
```

Serviços:

- API: `http://localhost:8000/docs`
- E-mails: `http://localhost:8025`
- MinIO: `http://localhost:9001`
- LiveKit: `ws://localhost:7880`

## Executar de forma simplificada

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.local.example .env
python -m uvicorn app.main:app --reload
```

Em outro terminal:

```bash
source .venv/bin/activate
cd backend
python -m app.worker
```

## Migrations

```bash
alembic upgrade head
```

## Testes

```bash
pytest -q
```

Os testes end-to-end exigem as dependências instaladas, incluindo `aiosqlite` para o banco temporário.

## Módulos adicionais da v2

- Checkout idempotente.
- Webhooks persistidos e deduplicados.
- Bloqueio de tentativas de login.
- Verificação de e-mail.
- Arquivos com metadados e checksum.
- Dispositivos push.
- Campanhas em massa.
- Outbox e worker.
- Rotinas de assinatura, agenda e urgência.
- Exportação e exclusão LGPD.
- Auditoria administrativa.
- Readiness e métricas.
