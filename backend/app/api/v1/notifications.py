from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.entities import Notification, User
from app.schemas.api import MessageResponse, NotificationOut

router = APIRouter(prefix="/notifications", tags=["Notificações"])


@router.get("", response_model=list[NotificationOut])
async def list_notifications(unread_only: bool = False, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    query = select(Notification).where(Notification.user_id == current_user.id).order_by(Notification.created_at.desc())
    if unread_only:
        query = query.where(Notification.is_read.is_(False))
    return list((await db.scalars(query.limit(200))).all())


@router.patch("/{notification_id}/read", response_model=NotificationOut)
async def mark_read(notification_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    item = await db.scalar(select(Notification).where(Notification.id == notification_id, Notification.user_id == current_user.id))
    if not item:
        raise HTTPException(status_code=404, detail="Notificação não encontrada")
    item.is_read = True
    await db.commit()
    await db.refresh(item)
    return item


@router.post("/read-all", response_model=MessageResponse)
async def read_all(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await db.execute(update(Notification).where(Notification.user_id == current_user.id).values(is_read=True))
    await db.commit()
    return MessageResponse(message="Todas as notificações foram marcadas como lidas")
