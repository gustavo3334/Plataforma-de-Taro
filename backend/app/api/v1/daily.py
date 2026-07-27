from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.entities import DailyJourney, User, utcnow
from app.schemas.api import DailyJourneyOut, DailyQuestionRequest
from app.services.ai_engine import local_ai_response

router = APIRouter(prefix="/daily", tags=["Jornada diária"])
TZ = ZoneInfo("America/Sao_Paulo")


async def get_or_create(db: AsyncSession, user_id: str) -> DailyJourney:
    today = datetime.now(TZ).date()
    journey = await db.scalar(select(DailyJourney).where(DailyJourney.user_id == user_id, DailyJourney.journey_date == today))
    if not journey:
        journey = DailyJourney(user_id=user_id, journey_date=today)
        db.add(journey)
        await db.commit()
        await db.refresh(journey)
    return journey


@router.get("/today", response_model=DailyJourneyOut)
async def today(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await get_or_create(db, current_user.id)


@router.post("/energy", response_model=DailyJourneyOut)
async def reveal_energy(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    journey = await get_or_create(db, current_user.id)
    if journey.energy_used:
        return journey
    energies = [
        {"title": "Energia de clareza", "message": "Hoje favorece conversas honestas e escolhas simples.", "color": "dourado", "number": 3, "crystal": "citrino"},
        {"title": "Energia de proteção", "message": "Preserve seus limites e não carregue responsabilidades que não são suas.", "color": "violeta", "number": 7, "crystal": "ametista"},
        {"title": "Energia de movimento", "message": "Um pequeno passo consistente terá mais força que uma decisão impulsiva.", "color": "azul", "number": 5, "crystal": "sodalita"},
    ]
    journey.energy_result = energies[datetime.now(TZ).toordinal() % len(energies)]
    journey.energy_used = True
    await db.commit()
    await db.refresh(journey)
    return journey


@router.post("/question", response_model=DailyJourneyOut)
async def ask_daily(payload: DailyQuestionRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    journey = await get_or_create(db, current_user.id)
    if not journey.energy_used:
        raise HTTPException(status_code=400, detail="Leia primeiro a energia diária")
    if journey.question_used:
        raise HTTPException(status_code=409, detail="A pergunta gratuita de hoje já foi utilizada")
    journey.question = payload.question
    journey.question_answer = local_ai_response(payload.question, current_user.name)
    journey.question_used = True
    journey.completed_at = utcnow()
    await db.commit()
    await db.refresh(journey)
    return journey
