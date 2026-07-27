from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import (
    Appointment,
    AppointmentStatus,
    BroadcastCampaign,
    CampaignStatus,
    DataRequestStatus,
    DataRequestType,
    DataSubjectRequest,
    IdempotencyRecord,
    LoginAttempt,
    Notification,
    Order,
    OrderStatus,
    Payment,
    RefreshToken,
    Subscription,
    SubscriptionStatus,
    TarotReading,
    User,
    UserPlan,
    WebhookEvent,
    utcnow,
)
from app.services.notifications import notify
from app.services.outbox import enqueue_event
from app.services.storage import store_bytes


async def activate_scheduled_campaigns(db: AsyncSession) -> int:
    rows = list(await db.scalars(
        select(BroadcastCampaign).where(
            BroadcastCampaign.status == CampaignStatus.SCHEDULED,
            BroadcastCampaign.scheduled_at.is_not(None),
            BroadcastCampaign.scheduled_at <= utcnow(),
        )
    ))
    for campaign in rows:
        campaign.status = CampaignStatus.RUNNING
        campaign.started_at = utcnow()
        await enqueue_event(
            db,
            event_type="broadcast.dispatch",
            aggregate_type="broadcast_campaign",
            aggregate_id=campaign.id,
            payload={"campaign_id": campaign.id},
        )
    return len(rows)


async def expire_subscriptions(db: AsyncSession) -> int:
    rows = list(await db.scalars(
        select(Subscription).where(
            Subscription.status == SubscriptionStatus.ACTIVE,
            Subscription.expires_at.is_not(None),
            Subscription.expires_at <= utcnow(),
        )
    ))
    for subscription in rows:
        subscription.status = SubscriptionStatus.EXPIRED
        user = await db.get(User, subscription.user_id)
        if user:
            another = await db.scalar(select(Subscription.id).where(
                Subscription.user_id == user.id,
                Subscription.status == SubscriptionStatus.ACTIVE,
                Subscription.id != subscription.id,
                Subscription.expires_at > utcnow(),
            ))
            if not another:
                user.plan = UserPlan.FREE
            await notify(
                db,
                user.id,
                "subscription_expired",
                "Sua assinatura VIP expirou",
                "Renove o plano para continuar acessando os recursos exclusivos.",
                {"subscription_id": subscription.id},
            )
    return len(rows)


async def send_urgent_order_reminders(db: AsyncSession) -> int:
    now = utcnow()
    rows = list(await db.scalars(select(Order).where(
        Order.status.in_([OrderStatus.PAID, OrderStatus.IN_PROGRESS]),
        Order.deadline_at.is_not(None),
        Order.deadline_at > now,
    )))
    count = 0
    for order in rows:
        minutes = int((order.deadline_at - now).total_seconds() // 60)
        stage = 30 if 15 < minutes <= 30 else 15 if 5 < minutes <= 15 else 5 if 0 < minutes <= 5 else None
        if not stage:
            continue
        notification_type = f"urgent{stage}_{order.id}"
        exists = await db.scalar(select(Notification.id).where(Notification.user_id == order.user_id, Notification.type == notification_type))
        if not exists:
            await notify(
                db,
                order.user_id,
                notification_type,
                "Atendimento urgente em andamento",
                f"Seu atendimento urgente está com prazo de aproximadamente {stage} minutos.",
                {"order_id": order.id, "minutes": stage},
            )
            count += 1
    return count


async def send_appointment_reminders(db: AsyncSession) -> int:
    tz = ZoneInfo(settings.timezone)
    now_local = datetime.now(tz)
    today = now_local.date()
    tomorrow = today + timedelta(days=1)
    rows = list(await db.scalars(select(Appointment).where(
        Appointment.status.in_([AppointmentStatus.SCHEDULED, AppointmentStatus.CONFIRMED]),
        Appointment.appointment_date.in_([today, tomorrow]),
    )))
    count = 0
    for appointment in rows:
        local_dt = datetime.combine(appointment.appointment_date, appointment.start_time, tzinfo=tz)
        delta_minutes = int((local_dt - now_local).total_seconds() // 60)
        stage = "24h" if 1380 <= delta_minutes <= 1500 else "30m" if 20 <= delta_minutes <= 40 else None
        if not stage:
            continue
        notification_type = f"appt{stage}_{appointment.id}"
        exists = await db.scalar(select(Notification.id).where(
            Notification.user_id == appointment.user_id,
            Notification.type == notification_type,
        ))
        if not exists:
            text = "Sua consulta começa amanhã." if stage == "24h" else "Sua consulta começa em cerca de 30 minutos."
            await notify(
                db,
                appointment.user_id,
                notification_type,
                "Lembrete de consulta",
                text,
                {"appointment_id": appointment.id, "stage": stage},
            )
            count += 1
    return count


def _serialize_model(row, fields: list[str]) -> dict:
    data = {}
    for field in fields:
        value = getattr(row, field, None)
        if hasattr(value, "value"):
            value = value.value
        if isinstance(value, (datetime,)):
            value = value.isoformat()
        data[field] = value
    return data


async def _build_user_export(db: AsyncSession, user: User) -> bytes:
    orders = list(await db.scalars(select(Order).where(Order.user_id == user.id)))
    payments = list(await db.scalars(select(Payment).where(Payment.user_id == user.id)))
    appointments = list(await db.scalars(select(Appointment).where(Appointment.user_id == user.id)))
    readings = list(await db.scalars(select(TarotReading).where(TarotReading.user_id == user.id)))
    notifications = list(await db.scalars(select(Notification).where(Notification.user_id == user.id)))
    payload = {
        "generated_at": utcnow().isoformat(),
        "user": _serialize_model(user, [
            "id", "name", "email", "phone", "role", "plan", "birth_date", "birth_time",
            "birth_city", "main_interest", "is_verified", "is_over_18", "accepted_terms_at", "created_at",
        ]),
        "orders": [_serialize_model(item, ["id", "service_id", "amount_cents", "status", "question", "response_text", "deadline_at", "created_at"]) for item in orders],
        "payments": [_serialize_model(item, ["id", "order_id", "subscription_id", "content_id", "provider", "amount_cents", "method", "status", "created_at"]) for item in payments],
        "appointments": [_serialize_model(item, ["id", "service_id", "appointment_date", "start_time", "end_time", "status", "notes", "created_at"]) for item in appointments],
        "tarot_readings": [_serialize_model(item, ["id", "question", "theme", "spread", "deck", "cards", "interpretation", "is_favorite", "created_at"]) for item in readings],
        "notifications": [_serialize_model(item, ["id", "type", "title", "message", "data", "is_read", "created_at"]) for item in notifications],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8")


async def process_data_subject_requests(db: AsyncSession) -> int:
    rows = list(await db.scalars(select(DataSubjectRequest).where(
        DataSubjectRequest.status == DataRequestStatus.PENDING,
        DataSubjectRequest.scheduled_for.is_not(None),
        DataSubjectRequest.scheduled_for <= utcnow(),
    ).limit(25)))
    for item in rows:
        item.status = DataRequestStatus.PROCESSING
        user = await db.get(User, item.user_id)
        if not user:
            item.status = DataRequestStatus.REJECTED
            continue
        if item.request_type == DataRequestType.EXPORT:
            content = await _build_user_export(db, user)
            stored = await store_bytes(
                filename=f"dados-{user.id}.json",
                content=content,
                content_type="application/json",
                folder="privacy",
            )
            item.result_url = stored.url
            item.status = DataRequestStatus.COMPLETED
            item.completed_at = utcnow()
            await notify(db, user.id, "privacy_export", "Exportação de dados concluída", "Seu arquivo de dados está pronto.", {"result_url": stored.url})
        elif item.request_type == DataRequestType.DELETE:
            user.is_active = False
            user.is_blocked = True
            user.email = f"deleted-{user.id}@invalid.local"
            user.phone = None
            user.name = "Conta excluída"
            user.avatar_url = None
            user.birth_date = None
            user.birth_time = None
            user.birth_city = None
            user.main_interest = None
            user.notification_preferences = {}
            item.status = DataRequestStatus.COMPLETED
            item.completed_at = utcnow()
        else:
            item.status = DataRequestStatus.COMPLETED
            item.completed_at = utcnow()
    return len(rows)


async def cleanup_security_records(db: AsyncSession) -> int:
    now = utcnow()
    result_count = 0
    statements = [
        delete(LoginAttempt).where(LoginAttempt.created_at < now - timedelta(days=30)),
        delete(IdempotencyRecord).where(IdempotencyRecord.expires_at < now),
        delete(RefreshToken).where(RefreshToken.expires_at < now - timedelta(days=7)),
        delete(WebhookEvent).where(WebhookEvent.received_at < now - timedelta(days=settings.lgpd_data_retention_days)),
    ]
    for statement in statements:
        result = await db.execute(statement)
        result_count += int(result.rowcount or 0)
    return result_count


async def run_maintenance(db: AsyncSession) -> dict[str, int]:
    result = {
        "scheduled_campaigns": await activate_scheduled_campaigns(db),
        "expired_subscriptions": await expire_subscriptions(db),
        "urgent_reminders": await send_urgent_order_reminders(db),
        "appointment_reminders": await send_appointment_reminders(db),
        "privacy_requests": await process_data_subject_requests(db),
        "cleaned_records": await cleanup_security_records(db),
    }
    await db.commit()
    return result
