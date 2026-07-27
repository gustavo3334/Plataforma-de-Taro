from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Notification
from app.services.outbox import enqueue_event


async def notify(
    db: AsyncSession,
    user_id: str,
    type_: str,
    title: str,
    message: str,
    data: dict | None = None,
) -> Notification:
    payload = data or {}
    item = Notification(user_id=user_id, type=type_, title=title, message=message, data=payload)
    db.add(item)
    await db.flush()
    await enqueue_event(
        db,
        event_type="notification.push",
        aggregate_type="notification",
        aggregate_id=item.id,
        payload={
            "notification_id": item.id,
            "user_id": user_id,
            "title": title,
            "message": message,
            "data": payload,
        },
    )
    return item
