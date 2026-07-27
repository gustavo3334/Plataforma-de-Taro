from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.entities import AccessLevel, Content, ContentProgress, ContentPurchase, ContentStatus, User, UserPlan
from app.schemas.api import ContentProgressOut, ContentProgressUpdate

router = APIRouter(prefix="/content-progress", tags=["Progresso de conteúdos"])


async def ensure_access(db: AsyncSession, user: User, content: Content) -> None:
    if content.status != ContentStatus.PUBLISHED:
        raise HTTPException(status_code=404, detail="Conteúdo não encontrado")
    if content.access_level == AccessLevel.FREE or user.role.value == "admin":
        return
    if content.access_level == AccessLevel.VIP and user.plan == UserPlan.VIP:
        return
    if content.access_level == AccessLevel.PAID:
        purchase = await db.scalar(select(ContentPurchase).where(ContentPurchase.user_id == user.id, ContentPurchase.content_id == content.id))
        if purchase:
            return
    raise HTTPException(status_code=403, detail="Você não possui acesso a este conteúdo")


@router.get("", response_model=list[ContentProgressOut])
async def list_progress(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(ContentProgress).where(ContentProgress.user_id == current_user.id).order_by(ContentProgress.updated_at.desc()))).all())


@router.put("/{content_id}", response_model=ContentProgressOut)
async def update_progress(content_id: str, payload: ContentProgressUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    content = await db.get(Content, content_id)
    if not content:
        raise HTTPException(status_code=404, detail="Conteúdo não encontrado")
    await ensure_access(db, current_user, content)
    item = await db.scalar(select(ContentProgress).where(ContentProgress.user_id == current_user.id, ContentProgress.content_id == content_id))
    if not item:
        item = ContentProgress(user_id=current_user.id, content_id=content_id)
        db.add(item)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    if item.progress_percent >= 100:
        item.is_completed = True
    await db.commit()
    await db.refresh(item)
    return item
