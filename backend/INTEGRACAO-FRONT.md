# Integração do front com a API

O SDK está em:

```text
frontend-integration/api-client.js
```

Ele gerencia JWT, refresh automático e chamadas dos módulos principais.

## URL

```javascript
window.KELI_API_URL = 'https://api.seudominio.com/api/v1';
```

Quando front e API estão no mesmo domínio, o padrão `/api/v1` funciona sem alteração.

## Checkout idempotente

```javascript
const payment = await KeliAPI.checkout({ order_id, method: 'pix' });
```

O SDK envia `Idempotency-Key` automaticamente para impedir cobranças duplicadas em reenvios.

## Upload

```javascript
const asset = await KeliAPI.uploadFile(file, 'profile', false);
```

## Push

```javascript
await KeliAPI.registerDevice({
  provider: 'web',
  token: pushToken,
  device_name: 'Chrome',
  platform: 'web'
});
```

## LGPD

```javascript
await KeliAPI.saveConsent({ consent_type: 'marketing', version: '1.0', granted: true });
await KeliAPI.createPrivacyRequest({ request_type: 'export', reason: 'Solicitação da cliente' });
```

## Campanhas administrativas

```javascript
const campaign = await KeliAPI.createBroadcast({
  name: 'Aviso de live',
  channel: 'in_app',
  title: 'Keli Kali ao vivo',
  message: 'A live começará em breve.',
  audience: 'vip'
});
await KeliAPI.sendBroadcast(campaign.id);
```
