# Implantação em produção

## Requisitos

- Domínio com HTTPS.
- PostgreSQL gerenciado.
- Redis gerenciado.
- Bucket S3 ou Cloudflare R2.
- SMTP transacional.
- Mercado Pago.
- LiveKit Cloud ou servidor LiveKit.
- Conta de IA quando `AI_PROVIDER=openai`.
- Firebase quando `PUSH_PROVIDER=firebase`.
- Meta Cloud API quando `WHATSAPP_PROVIDER=meta`.

## Configuração

Copie `.env.example` para `.env` e defina:

```env
ENVIRONMENT=production
DEBUG=false
AUTO_CREATE_TABLES=false
AUTO_SEED=false
SECRET_KEY=<chave aleatória longa>
DEFAULT_ADMIN_PASSWORD=<senha forte>
DATABASE_URL=<postgresql+asyncpg>
REDIS_URL=<redis>
STORAGE_PROVIDER=s3
EMAIL_PROVIDER=smtp
PAYMENT_PROVIDER=mercadopago
LIVE_PROVIDER=livekit
```

A aplicação bloqueia o boot se detectar configuração insegura.

## Deploy

1. Crie banco e Redis.
2. Crie bucket e política de acesso.
3. Configure domínio da API e do front.
4. Cadastre webhook HTTPS no Mercado Pago.
5. Cadastre redirects do Google e Apple.
6. Configure LiveKit.
7. Execute migrations:

```bash
alembic upgrade head
```

8. Execute o seed uma única vez:

```bash
python seed.py
```

9. Inicie API e worker como processos separados.
10. Execute o smoke test contra o domínio publicado.

## Processos necessários

```text
web:    uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers
worker: python -m app.worker
```

## Backups

- PostgreSQL: backup diário e teste de restauração mensal.
- Bucket: versionamento e política de retenção.
- Segredos: gerenciador de segredos da hospedagem.

## Escala

A API pode ter múltiplas réplicas. Redis centraliza rate limiting. O worker pode ser replicado quando a fila crescer, desde que a implantação use locking/claims transacionais no banco para processamento concorrente.
