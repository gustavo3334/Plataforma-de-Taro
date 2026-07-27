# Validação técnica — v5 Vercel

- Entry point Vercel: `api/index.py`.
- Python fixado em 3.12.
- Front-end incluído no bundle e servido em `/app/`.
- API e front usam a mesma origem.
- SQLite permanece apenas para desenvolvimento local.
- Produção recusa SQLite, segredo fraco, armazenamento local e provedores críticos em modo dev.
- PostgreSQL gerenciado aceito via `postgresql://`/`postgres://` e normalizado para asyncpg.
- URLs Neon com `channel_binding`/`sslnegotiation` são saneadas para asyncpg; `sslmode` é preservado.
- R2/S3 usa upload direto por URL pré-assinada e download privado por URL assinada temporária.
- Worker contínuo foi convertido em endpoints protegidos para Vercel Cron.
- Mercado Pago retorna para o front `/app/`.
- `.env`, bancos locais, `.venv` e `.vercel` são ignorados pelo Git.
