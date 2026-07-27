from __future__ import annotations

import hashlib
import hmac
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.entities import BroadcastRecipient, DeliveryStatus, WebhookEvent, utcnow

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.get("/whatsapp", include_in_schema=False)
async def verify_whatsapp(
    mode: str | None = Query(default=None, alias="hub.mode"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
    verify_token: str | None = Query(default=None, alias="hub.verify_token"),
):
    if mode == "subscribe" and verify_token and hmac.compare_digest(verify_token, settings.whatsapp_verify_token or ""):
        return Response(content=challenge or "", media_type="text/plain")
    raise HTTPException(status_code=403, detail="Falha na verificação do webhook")


@router.post("/whatsapp", include_in_schema=False)
async def whatsapp_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    raw = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if settings.whatsapp_access_token and signature:
        expected = "sha256=" + hmac.new(settings.whatsapp_access_token.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise HTTPException(status_code=401, detail="Assinatura do webhook inválida")
    payload = json.loads(raw or b"{}")
    event_key = hashlib.sha256(raw).hexdigest()
    existing = await db.scalar(select(WebhookEvent).where(WebhookEvent.provider == "whatsapp", WebhookEvent.event_key == event_key))
    if existing and existing.processed:
        return {"message": "Webhook já processado"}
    event = existing or WebhookEvent(provider="whatsapp", event_key=event_key, event_type="status", payload=payload)
    if not existing:
        db.add(event)
        await db.flush()

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for status_item in value.get("statuses", []):
                provider_id = str(status_item.get("id") or "")
                delivery = await db.scalar(select(BroadcastRecipient).where(BroadcastRecipient.provider_message_id == provider_id))
                if delivery:
                    status_value = str(status_item.get("status") or "").lower()
                    if status_value in {"sent", "read"}:
                        delivery.status = DeliveryStatus.DELIVERED if status_value == "read" else DeliveryStatus.SENT
                        delivery.delivered_at = utcnow() if status_value == "read" else delivery.delivered_at
                    elif status_value == "failed":
                        delivery.status = DeliveryStatus.FAILED
                        delivery.error_message = json.dumps(status_item.get("errors") or [], ensure_ascii=False)[:2000]
    event.processed = True
    event.processed_at = utcnow()
    await db.commit()
    return {"message": "Webhook recebido"}
