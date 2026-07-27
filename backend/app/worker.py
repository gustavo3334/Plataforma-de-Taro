from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.core.runtime import configure_logging
from app.db.session import SessionLocal
from app.models.entities import (
    BroadcastCampaign,
    BroadcastRecipient,
    CampaignStatus,
    DeliveryStatus,
    DeviceToken,
    Notification,
    OutboxEvent,
    User,
    UserPlan,
    utcnow,
)
from app.services.email_service import send_email
from app.services.outbox import pending_events
from app.services.maintenance import run_maintenance
from app.services.push_service import send_push
from app.services.whatsapp_service import send_whatsapp_text

logger = logging.getLogger("keli.worker")


async def _audience_users(db, audience: str) -> list[User]:
    query = select(User).where(User.is_active.is_(True), User.is_blocked.is_(False))
    if audience == "vip":
        query = query.where(User.plan == UserPlan.VIP)
    elif audience == "free":
        query = query.where(User.plan == UserPlan.FREE)
    return list(await db.scalars(query))


async def _deliver_campaign(db, campaign: BroadcastCampaign) -> None:
    users = await _audience_users(db, campaign.audience)
    campaign.total_recipients = len(users)
    title = campaign.title or "Oráculos Keli Kali"

    for user in users:
        recipient = await db.scalar(
            select(BroadcastRecipient).where(
                BroadcastRecipient.campaign_id == campaign.id,
                BroadcastRecipient.user_id == user.id,
            )
        )
        if recipient and recipient.status == DeliveryStatus.SENT:
            continue
        if not recipient:
            recipient = BroadcastRecipient(campaign_id=campaign.id, user_id=user.id)
            db.add(recipient)
            await db.flush()
        recipient.status = DeliveryStatus.PROCESSING
        try:
            provider_message_id = None
            if campaign.channel == "in_app":
                db.add(Notification(user_id=user.id, type="broadcast", title=title, message=campaign.message, data={"campaign_id": campaign.id}))
                provider_message_id = "in-app"
            elif campaign.channel == "email":
                await send_email(user.email, title, campaign.message)
                provider_message_id = "email"
            elif campaign.channel == "whatsapp":
                if not user.phone:
                    raise RuntimeError("Usuário sem telefone")
                provider_message_id = await send_whatsapp_text(user.phone, campaign.message)
            elif campaign.channel == "push":
                tokens = list(await db.scalars(select(DeviceToken).where(DeviceToken.user_id == user.id, DeviceToken.is_active.is_(True))))
                if not tokens:
                    raise RuntimeError("Usuário sem dispositivo push")
                for token in tokens:
                    provider_message_id = await send_push(token.token, title, campaign.message, {"campaign_id": campaign.id})
            else:
                raise RuntimeError("Canal não suportado")
            recipient.status = DeliveryStatus.SENT
            recipient.provider_message_id = provider_message_id
            recipient.sent_at = utcnow()
            campaign.sent_count += 1
        except Exception as exc:
            logger.exception("Falha ao entregar campanha %s para %s", campaign.id, user.id)
            recipient.status = DeliveryStatus.FAILED
            recipient.error_message = str(exc)[:2000]
            campaign.failed_count += 1

    campaign.status = CampaignStatus.COMPLETED
    campaign.completed_at = utcnow()


async def process_event(db, event: OutboxEvent) -> None:
    event.status = DeliveryStatus.PROCESSING
    event.attempts += 1
    try:
        if event.event_type == "broadcast.dispatch":
            campaign = await db.get(BroadcastCampaign, event.payload.get("campaign_id"))
            if campaign and campaign.status != CampaignStatus.CANCELLED:
                await _deliver_campaign(db, campaign)
        elif event.event_type == "notification.push":
            user_id = event.payload.get("user_id")
            tokens = list(await db.scalars(select(DeviceToken).where(
                DeviceToken.user_id == user_id,
                DeviceToken.is_active.is_(True),
            )))
            for token in tokens:
                await send_push(
                    token.token,
                    str(event.payload.get("title") or "Oráculos Keli Kali"),
                    str(event.payload.get("message") or ""),
                    event.payload.get("data") or {},
                )
        event.status = DeliveryStatus.SENT
        event.processed_at = utcnow()
        event.last_error = None
    except Exception as exc:
        event.status = DeliveryStatus.FAILED if event.attempts >= 5 else DeliveryStatus.PENDING
        event.last_error = str(exc)[:2000]
        logger.exception("Falha no evento %s", event.id)


async def run_once() -> int:
    async with SessionLocal() as db:
        events = await pending_events(db)
        for event in events:
            await process_event(db, event)
        await db.commit()
        return len(events)


async def run_maintenance_once() -> dict[str, int]:
    async with SessionLocal() as db:
        return await run_maintenance(db)


async def main() -> None:
    configure_logging()
    logger.info("Worker iniciado")
    loop = asyncio.get_running_loop()
    last_maintenance = 0.0
    while True:
        count = await run_once()
        now = loop.time()
        if now - last_maintenance >= 60:
            try:
                result = await run_maintenance_once()
                logger.info("Manutenção concluída: %s", result)
            except Exception:
                logger.exception("Falha na manutenção periódica")
            last_maintenance = now
        await asyncio.sleep(1 if count else 5)


if __name__ == "__main__":
    asyncio.run(main())
