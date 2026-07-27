from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_vip
from app.db.session import get_db
from app.models.entities import TarotReading, User
from app.schemas.api import TarotReadingOut, TarotRequest
from app.services.tarot_engine import draw_cards, interpret

router = APIRouter(prefix="/tarot", tags=["Tarot"])


@router.post("/readings", response_model=TarotReadingOut, status_code=status.HTTP_201_CREATED)
async def create_reading(payload: TarotRequest, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    theme, cards = draw_cards(payload.question, current_user.id, payload.spread, payload.deck)
    reading = TarotReading(
        user_id=current_user.id,
        question=payload.question,
        theme=theme,
        spread=payload.spread,
        deck=payload.deck,
        cards=cards,
        interpretation=interpret(payload.question, theme, cards),
    )
    db.add(reading)
    await db.commit()
    await db.refresh(reading)
    return reading


@router.get("/readings", response_model=list[TarotReadingOut])
async def list_readings(
    favorite_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_vip),
    db: AsyncSession = Depends(get_db),
):
    query = select(TarotReading).where(TarotReading.user_id == current_user.id).order_by(TarotReading.created_at.desc()).limit(limit)
    if favorite_only:
        query = query.where(TarotReading.is_favorite.is_(True))
    return list((await db.scalars(query)).all())


@router.get("/readings/{reading_id}", response_model=TarotReadingOut)
async def get_reading(reading_id: str, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    reading = await db.scalar(select(TarotReading).where(TarotReading.id == reading_id, TarotReading.user_id == current_user.id))
    if not reading:
        raise HTTPException(status_code=404, detail="Leitura não encontrada")
    return reading


@router.patch("/readings/{reading_id}/favorite", response_model=TarotReadingOut)
async def favorite_reading(reading_id: str, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    reading = await db.scalar(select(TarotReading).where(TarotReading.id == reading_id, TarotReading.user_id == current_user.id))
    if not reading:
        raise HTTPException(status_code=404, detail="Leitura não encontrada")
    reading.is_favorite = not reading.is_favorite
    await db.commit()
    await db.refresh(reading)
    return reading
