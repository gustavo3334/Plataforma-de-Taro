# Integrações externas

## Mercado Pago

```env
PAYMENT_PROVIDER=mercadopago
MERCADO_PAGO_ACCESS_TOKEN=
MERCADO_PAGO_WEBHOOK_SECRET=
PUBLIC_BASE_URL=https://api.seudominio.com
```

Webhook:

```text
POST /api/v1/payments/webhook/mercadopago
```

A API valida assinatura, tolerância de horário, idempotência do evento e consulta o pagamento no provedor antes de liberar produto, conteúdo ou VIP.

## OpenAI

```env
AI_PROVIDER=openai
OPENAI_API_KEY=
OPENAI_MODEL=
```

A chave fica apenas no backend.

## LiveKit

```env
LIVE_PROVIDER=livekit
LIVEKIT_URL=wss://...
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
```

O cliente assiste sem câmera. O administrador publica câmera e áudio. A liberação de microfone do cliente depende da aprovação de fala.

## S3 / Cloudflare R2

```env
STORAGE_PROVIDER=s3
S3_ENDPOINT_URL=
S3_ACCESS_KEY_ID=
S3_SECRET_ACCESS_KEY=
S3_BUCKET=
S3_REGION=auto
STORAGE_PUBLIC_BASE_URL=
```

## SMTP

```env
EMAIL_PROVIDER=smtp
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=
SMTP_USE_TLS=true
```

## Google e Apple

```env
GOOGLE_CLIENT_ID=
APPLE_CLIENT_ID=
```

Os tokens recebidos pelo front são validados no backend.

## Firebase Push

```env
PUSH_PROVIDER=firebase
FIREBASE_CREDENTIALS_JSON=<JSON ou caminho do arquivo>
```

## WhatsApp Meta Cloud API

```env
WHATSAPP_PROVIDER=meta
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_VERIFY_TOKEN=
```

Webhook:

```text
GET  /api/v1/webhooks/whatsapp
POST /api/v1/webhooks/whatsapp
```
