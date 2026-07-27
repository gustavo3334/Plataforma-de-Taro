# Arquitetura técnica

## Visão geral

```text
Navegador / PWA
       │
       ▼
FastAPI ───────────── LiveKit
  │  │  │
  │  │  └──────────── Provedores externos
  │  │                 Mercado Pago / OpenAI / Google / Apple / Meta / Firebase
  │  │
  │  └─────────────── Redis
  │                    Cache / rate limit / coordenação
  │
  ├────────────────── PostgreSQL
  │                    Dados transacionais
  │
  ├────────────────── S3 / Cloudflare R2 / MinIO
  │                    Imagens / vídeos / PDFs / exportações
  │
  └────────────────── Outbox + Worker
                       Push / campanhas / lembretes / expirações / LGPD
```

## Camadas

### API

Rotas versionadas em `app/api/v1`. A API valida autenticação, autorização, entrada, regras de negócio e respostas.

### Domínio e persistência

Os modelos SQLAlchemy estão em `app/models/entities.py`. O banco é acessado com sessões assíncronas. Alembic controla migrations.

### Serviços

- `ai_provider.py`: IA local ou OpenAI.
- `mercadopago_service.py`: checkout e consulta de pagamentos.
- `livekit_service.py`: criação de tokens e permissões.
- `storage.py`: local ou S3/R2.
- `email_service.py`: console ou SMTP.
- `push_service.py`: local ou Firebase.
- `whatsapp_service.py`: local ou Meta Cloud API.
- `notifications.py`: notificação interna e evento de push.
- `maintenance.py`: assinaturas, lembretes, LGPD e limpeza.

### Outbox e worker

Operações externas não são executadas dentro da transação principal. A API grava um `outbox_event`; o worker processa depois. Isso reduz perda de mensagens e evita que falhas externas desfaçam pedidos ou pagamentos.

### Segurança

- JWT de acesso e refresh.
- Rotação e revogação de refresh tokens.
- Hash de senha com scrypt.
- Bloqueio temporário de login.
- Rate limiting em Redis com fallback em memória.
- Cabeçalhos de segurança.
- CORS controlado.
- Validação de assinatura de webhooks.
- Idempotência no checkout.
- Auditoria administrativa.

## Módulos

- Autenticação e perfis.
- Planos Free e VIP.
- Jornada diária.
- Tarot e Baralho Cigano.
- IA Keli.
- Consultas, pedidos e respostas em vídeo.
- Tiragem urgente com prazo.
- Pagamentos e assinaturas.
- Agenda.
- Conteúdos e progresso.
- Astrologia.
- Jogos e carteira.
- Comunidade.
- Lives.
- Notificações e dispositivos.
- Campanhas em massa.
- Suporte.
- Arquivos.
- LGPD.
- Auditoria e observabilidade.
