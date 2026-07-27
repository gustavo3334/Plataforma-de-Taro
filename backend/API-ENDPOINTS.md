# Mapa de endpoints

A documentação interativa completa fica em `/docs`.

## Autenticação

```text
POST /auth/register
POST /auth/login
POST /auth/social
POST /auth/refresh
POST /auth/logout
GET  /auth/me
POST /auth/forgot-password
POST /auth/reset-password
POST /auth/verify-email
POST /auth/resend-verification
```

## Usuário e plano

```text
GET/PATCH /users/me
POST      /users/me/change-password
DELETE    /users/me
GET       /daily/today
POST      /daily/energy
POST      /daily/question
```

## Catálogo, pedidos e pagamento

```text
GET  /services
POST /orders
GET  /orders/me
POST /payments/checkout
POST /payments/dev/{payment_id}/approve
GET  /payments/me
GET  /payments/subscriptions/me
POST /payments/subscriptions/me/cancel
```

## Agenda, Tarot e IA

```text
GET/POST /appointments
GET      /appointments/availability
POST     /tarot/readings
GET      /tarot/readings
POST     /ai/conversations
POST     /ai/conversations/{id}/messages
```

## Conteúdos, arquivos e comunidade

```text
GET/POST /contents
POST     /contents/admin/publish-with-file
POST     /files/upload
GET      /files/me
GET      /community/feed
POST     /community/posts
```

## Live

```text
GET  /live/active
POST /live/admin
POST /live/admin/{id}/start
POST /live/admin/{id}/end
POST /live/{id}/join
POST /live/{id}/request-speak
WS   /live/ws/{id}
```

## Notificações e campanhas

```text
GET  /notifications
POST /devices
POST /admin/broadcasts
POST /admin/broadcasts/{id}/send
GET  /admin/audit
```

## Sistema

```text
GET /system/liveness
GET /system/readiness
GET /system/frontend-config
GET /system/metrics
```
