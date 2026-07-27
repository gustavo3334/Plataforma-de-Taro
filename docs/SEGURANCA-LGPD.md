# Segurança e LGPD

## Controles implementados

- Confirmação +18 e aceite de termos.
- Registro versionado de consentimentos.
- Exportação de dados pessoais.
- Solicitação de exclusão com período de carência.
- Anonimização da conta.
- Histórico de auditoria.
- Revogação de sessões após alteração de senha.
- Proteção contra tentativas repetidas de login.
- Rate limiting.
- Idempotência de pagamentos.
- Webhooks assinados.
- Permissões server-side para Admin, Free e VIP.
- Validação de extensão, MIME, tamanho e checksum de arquivo.
- Segredos somente por variáveis de ambiente.

## Rotas de privacidade

```text
POST /api/v1/privacy/consents
GET  /api/v1/privacy/consents
POST /api/v1/privacy/requests
GET  /api/v1/privacy/requests
```

## Retenção

A limpeza periódica remove tentativas de login antigas, chaves de idempotência expiradas, refresh tokens antigos e webhooks fora do período configurado.

## Recomendações de operação

- Não usar a senha administrativa padrão.
- Não registrar tokens, senhas ou chaves em logs.
- Usar HTTPS obrigatório.
- Restringir CORS aos domínios reais.
- Revisar acessos administrativos mensalmente.
- Aplicar atualizações de dependências e imagens Docker.
- Realizar teste de restauração de backup.
