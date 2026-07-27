from __future__ import annotations

import httpx

from app.core.config import settings


BASE_URL = "https://api.mercadopago.com"


def _headers() -> dict[str, str]:
    if not settings.mercado_pago_access_token:
        raise RuntimeError("MERCADO_PAGO_ACCESS_TOKEN não configurado")
    return {"Authorization": f"Bearer {settings.mercado_pago_access_token}", "Content-Type": "application/json"}


async def create_preference(*, title: str, amount_cents: int, payer_email: str, external_reference: str) -> dict:
    payload = {
        "items": [{"title": title, "quantity": 1, "currency_id": "BRL", "unit_price": amount_cents / 100}],
        "payer": {"email": payer_email},
        "external_reference": external_reference,
        "notification_url": f"{settings.public_base_url}{settings.api_v1_prefix}/payments/webhook/mercadopago",
        "back_urls": {
            "success": f"{settings.frontend_public_url}?payment=success",
            "pending": f"{settings.frontend_public_url}?payment=pending",
            "failure": f"{settings.frontend_public_url}?payment=failure",
        },
        "auto_return": "approved",
    }
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(f"{BASE_URL}/checkout/preferences", headers=_headers(), json=payload)
        response.raise_for_status()
        return response.json()


async def get_payment(payment_id: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(f"{BASE_URL}/v1/payments/{payment_id}", headers=_headers())
        response.raise_for_status()
        return response.json()
