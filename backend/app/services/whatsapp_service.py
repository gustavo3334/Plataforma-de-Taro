from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger("keli.whatsapp")


async def send_whatsapp_text(phone: str, message: str) -> str:
    normalized = "".join(char for char in phone if char.isdigit())
    if settings.whatsapp_provider == "local":
        logger.info("WHATSAPP DEV | to=%s | message=%s", normalized, message)
        return f"local-{normalized}"
    if not settings.whatsapp_phone_number_id or not settings.whatsapp_access_token:
        raise RuntimeError("Credenciais da Meta Cloud API não configuradas")
    url = f"https://graph.facebook.com/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": normalized,
        "type": "text",
        "text": {"preview_url": False, "body": message},
    }
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return str((data.get("messages") or [{}])[0].get("id") or "sent")
