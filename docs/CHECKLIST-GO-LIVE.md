# Checklist de publicação

## Infraestrutura

- [ ] Domínio e HTTPS ativos.
- [ ] PostgreSQL configurado.
- [ ] Redis configurado.
- [ ] Bucket S3/R2 configurado.
- [ ] API e worker publicados separadamente.
- [ ] Backups automáticos ativos.

## Segurança

- [ ] `ENVIRONMENT=production`.
- [ ] `DEBUG=false`.
- [ ] `SECRET_KEY` longa e aleatória.
- [ ] Senha administrativa alterada.
- [ ] CORS restrito.
- [ ] Credenciais fora do Git.
- [ ] Webhooks validados.

## Integrações

- [ ] Mercado Pago aprovado, pendente, recusado e reembolso testados.
- [ ] SMTP testado.
- [ ] LiveKit testado entre dois aparelhos.
- [ ] Upload de vídeo testado.
- [ ] OpenAI testada, quando habilitada.
- [ ] Google e Apple testados, quando habilitados.
- [ ] Firebase testado, quando habilitado.
- [ ] WhatsApp testado, quando habilitado.

## Fluxos

- [ ] Cadastro e login.
- [ ] Recuperação e alteração de senha.
- [ ] Jornada diária.
- [ ] Assinatura VIP.
- [ ] Compra de consulta.
- [ ] Tiragem urgente.
- [ ] Resposta em vídeo.
- [ ] Agenda sem conflito.
- [ ] Conteúdo Free/VIP/Pago.
- [ ] Tarot e IA.
- [ ] Comunidade.
- [ ] Live e pedido de fala.
- [ ] Campanhas e notificações.
- [ ] Exportação e exclusão LGPD.
- [ ] Painel administrativo e auditoria.

## Validação final

```bash
python scripts/smoke-test.py
```
