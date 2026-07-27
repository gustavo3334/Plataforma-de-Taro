from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import DeliveryStatus, OutboxEvent, utcnow


async def enqueue_event(
    db: AsyncSession,
    *,
    event_type: str,
    aggregate_type: str,
    aggregate_id: str,
    payload: dict,
    delay_seconds: int = 0,
) -> OutboxEvent:
    event = OutboxEvent(
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=payload,
        available_at=utcnow() + timedelta(seconds=delay_seconds),
    )
    db.add(event)
    await db.flush()
    return event


async def pending_events(db: AsyncSession, limit: int = 100) -> list[OutboxEvent]:
    result = await db.scalars(
        select(OutboxEvent)
        .where(OutboxEvent.status == DeliveryStatus.PENDING, OutboxEvent.available_at <= utcnow())
        .order_by(OutboxEvent.created_at.asc())
        .limit(limit)
    )
    return list(result)
