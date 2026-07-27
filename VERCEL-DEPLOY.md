# Deploy na Vercel — Oráculos com Keli Kali v5

## Arquitetura

- `/app/`: front-end do aplicativo servido pelo FastAPI.
- `/api/v1/*`: API FastAPI.
- PostgreSQL externo: dados persistentes.
- Redis externo: rate-limit/cache/estado compartilhado.
- Cloudflare R2/S3: arquivos, vídeos, áudios e PDFs.
- LiveKit Cloud: áudio/vídeo das lives.
- Mercado Pago: checkout/webhook.
- OpenAI: IA Keli.
- SMTP, Firebase e WhatsApp Cloud API: comunicações.

## 1. Serviços externos

Crie PostgreSQL, Redis, R2/S3 e LiveKit antes do deploy. Copie `.env.production.example` e cadastre os valores em **Vercel > Settings > Environment Variables** para Production (e Preview quando desejar testar previews).

## 2. Banco

Use `DATABASE_URL` PostgreSQL com SSL. O código converte automaticamente `postgresql://` para o driver assíncrono e remove opções libpq incompatíveis com asyncpg.

Para um banco novo, rode a migration fora da Function antes de liberar tráfego:

```bash
cd backend
source .venv/bin/activate
DATABASE_URL='SUA_URL_POSTGRES' alembic upgrade head
DATABASE_URL='SUA_URL_POSTGRES' python seed.py
```

O seed é idempotente: cria o admin e os serviços apenas quando ainda não existem.

## 3. R2

O bucket pode permanecer privado. O app usa URL assinada para download e upload direto do navegador para o R2, evitando enviar vídeos grandes pelo corpo da Vercel Function.

Aplique no bucket a política CORS de `docs/R2-CORS.json`, trocando os domínios.

## 4. Mercado Pago

Webhook de produção:

`https://SEU-DOMINIO/api/v1/payments/webhook/mercadopago`

Retornos do checkout voltam para `/app/?payment=success|pending|failure`.

## 5. WhatsApp

Callback:

`https://SEU-DOMINIO/api/v1/webhooks/whatsapp`

Use o mesmo `WHATSAPP_VERIFY_TOKEN` cadastrado na Meta.

## 6. GitHub -> Vercel

Importe o repositório na Vercel. **Root Directory deve ficar na raiz do repositório** (não em `frontend` nem `backend`). Não configure Build Command nem Output Directory. O entrypoint está em `api/index.py` e também declarado no `pyproject.toml`.

Depois das variáveis configuradas, faça Redeploy. A raiz `/` redireciona para `/app/`.

## 7. Testes de produção

- `/api/v1/health`
- `/api/v1/system/readiness`
- cadastro/login/logout/refresh
- jornada diária
- checkout sandbox e webhook
- upload direto R2 + conteúdo VIP
- LiveKit em dois dispositivos
- cron/outbox
- recuperação de senha
- push e WhatsApp

## Vercel Cron

`vercel.json` chama:

- `/api/v1/cron/outbox` a cada 5 minutos;
- `/api/v1/cron/maintenance` a cada hora.

Cadastre `CRON_SECRET`; a Vercel envia automaticamente `Authorization: Bearer <CRON_SECRET>` às execuções de Cron.
