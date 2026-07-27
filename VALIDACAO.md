# Relatório de validação técnica

## Escopo entregue

- plataforma full stack com front integrado à API;
- FastAPI, PostgreSQL, Redis, Alembic e worker assíncrono;
- autenticação, JWT com refresh rotativo, RBAC e bloqueio de tentativas;
- jornada diária, VIP, consultas, pedidos, checkout e webhooks;
- Tarot, IA, astrologia, jogos, carteira, comunidade e suporte;
- conteúdos com upload local ou S3/R2;
- LiveKit/WebRTC, pedidos de fala e chat WebSocket;
- notificações internas, push, e-mail, WhatsApp e campanhas;
- LGPD, consentimentos, exportação e exclusão de dados;
- auditoria, idempotência, rate limiting, headers de segurança e métricas;
- Docker, CI, backup, restauração e modelo de deploy com HTTPS.

## Verificações executadas neste ambiente

- compilação de todos os módulos Python: aprovada;
- validação sintática de `api-client.js` e `backend-bridge.js`: aprovada;
- leitura dos dois arquivos Docker Compose como YAML: aprovada;
- coleta da suíte Pytest: 7 testes encontrados, sem erro de fixture;
- testes unitários de segurança/JWT e motor de Tarot: 4 aprovados;
- 122 operações de rota encontradas nos módulos da API;
- 44 modelos/tabelas de domínio encontrados;
- arquivos de migration, worker, scripts e documentação presentes.

## Limitação da validação local

O ambiente usado para montar o pacote não possui Docker nem os drivers `aiosqlite`, `asyncpg`, `redis` e LiveKit instalados. Por isso, a suíte de integração completa e a inicialização real do `docker compose` não puderam ser executadas aqui.

O projeto inclui essas dependências no `requirements.txt`, sete testes automatizados, healthchecks, smoke test e pipeline de CI. Ao executar com Docker Desktop, rode:

```bash
docker compose up --build -d
docker compose run --rm api pytest -q
python scripts/smoke-test.py
```

## Critério de produção

O sistema funciona localmente com provedores de desenvolvimento. Operações comerciais reais exigem credenciais pertencentes ao responsável pelo projeto:

- Mercado Pago;
- LiveKit Cloud ou servidor LiveKit público;
- OpenAI, quando a IA externa for escolhida;
- SMTP;
- S3/Cloudflare R2;
- Firebase, para push;
- Meta WhatsApp Cloud API;
- Google e Apple, para login social.

Quando `ENVIRONMENT=production`, o backend bloqueia a inicialização se detectar segredo fraco, SQLite, ausência de Redis, armazenamento local, pagamento não configurado, e-mail não configurado ou LiveKit não configurado.
