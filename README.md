# Oráculos com Keli Kali — Fullstack Vercel v5

Esta versão mantém o modo local da v4 e adiciona arquitetura de produção específica para Vercel: `api/index.py`, Python 3.12 fixado, PostgreSQL, Redis, Cloudflare R2/S3 com upload direto, LiveKit, Mercado Pago, OpenAI, SMTP, Firebase, WhatsApp e Vercel Cron.

**Tela principal:** `/app/`  
**API:** `/api/v1/`  
**Guia de deploy:** `VERCEL-DEPLOY.md`

---

# Oráculos com Keli Kali — Plataforma completa v2

Projeto full stack com front-end integrado, API FastAPI, PostgreSQL, Redis, armazenamento S3 compatível, e-mail local, LiveKit, worker assíncrono, pagamentos, IA, Tarot, agenda, conteúdos, comunidade, notificações e administração.

## Inicialização recomendada

É necessário ter o Docker Desktop aberto.

### macOS / Linux

```bash
chmod +x INICIAR-MAC.command
./INICIAR-MAC.command
```

### Windows

Execute:

```text
INICIAR-WINDOWS.bat
```

Também é possível iniciar manualmente:

```bash
docker compose up --build
```

## Endereços locais

- Aplicativo: `http://localhost:8000/app/`
- API Swagger: `http://localhost:8000/docs`
- Readiness: `http://localhost:8000/api/v1/system/readiness`
- Métricas: `http://localhost:8000/api/v1/system/metrics`
- E-mails locais: `http://localhost:8025`
- MinIO: `http://localhost:9001`
- LiveKit: `ws://localhost:7880`

## Acesso administrativo local

```text
E-mail: admin@kelikali.com
Senha: admin123
```

Altere a senha e a variável `DEFAULT_ADMIN_PASSWORD` antes de publicar.

## Serviços iniciados

| Serviço | Função |
|---|---|
| API | Regras de negócio, autenticação e integrações |
| PostgreSQL | Banco principal |
| Redis | Cache, rate limiting e coordenação |
| Worker | Campanhas, push, expirações e tarefas periódicas |
| MinIO | Emulação local de S3/R2 |
| Mailpit | Caixa de e-mail de desenvolvimento |
| LiveKit | Câmera, áudio e salas WebRTC |
| Front-end | Aplicação integrada servida pela API |

## Modos de execução

### Plataforma completa

Use Docker. Todos os serviços locais são iniciados juntos.

### Modo simplificado

Sem Docker, os scripts usam SQLite, arquivos locais, e-mail no console, pagamento demonstrativo, IA local e Live em modo de desenvolvimento.

## Teste operacional

Com a plataforma em execução:

```bash
python scripts/smoke-test.py
```

O teste verifica cadastro, JWT, jornada diária, pedido, checkout idempotente, pagamento local, LGPD, dispositivos, campanhas, worker, auditoria e Live.

## Produção

O projeto recusa inicialização com configuração insegura quando `ENVIRONMENT=production`. Para publicar, preencha credenciais reais de PostgreSQL, Redis, S3/R2, SMTP, Mercado Pago e LiveKit.

Consulte:

- `docs/ARQUITETURA.md`
- `docs/PRODUCAO.md`
- `docs/INTEGRACOES.md`
- `docs/SEGURANCA-LGPD.md`
- `docs/ENDPOINTS.md`
- `docs/CHECKLIST-GO-LIVE.md`

## Operação e qualidade

```bash
make up          # inicia a plataforma
make logs        # acompanha API e worker
make test        # executa a suíte dentro do Docker
make smoke       # valida o fluxo principal
make backup      # cria backup compactado do PostgreSQL
```

O repositório inclui:

- pipeline CI em `.github/workflows/ci.yml`;
- deploy HTTPS em `deploy/`;
- scripts de backup e restauração;
- preflight de produção em `scripts/preflight.py`;
- política de segurança em `SECURITY.md`;
- relatório de validação em `VALIDACAO.md`.
