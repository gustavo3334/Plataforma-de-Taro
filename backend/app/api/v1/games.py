from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import hashlib

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_vip
from app.db.session import get_db
from app.models.entities import GamePlay, GameProgress, TransactionType, User, Wallet, WalletTransaction
from app.schemas.api import GamePlayOut, GamePlayRequest, GameProgressOut

router = APIRouter(prefix="/games", tags=["Jogos"])
TZ = ZoneInfo("America/Sao_Paulo")

RESULTS = {
    "daily-card": [
        {"title": "A Estrela", "message": "Hoje favorece esperança, reconstrução e escolhas mais leves."},
        {"title": "A Força", "message": "Sua melhor ferramenta hoje é a firmeza tranquila, não a pressa."},
        {"title": "O Sol", "message": "Clareza e autenticidade abrem caminhos importantes."},
    ],
    "quiz": [
        {"title": "Intuição em expansão", "message": "Você percebe sinais, mas ganha mais precisão ao confirmar com fatos."},
        {"title": "Energia observadora", "message": "Você tende a analisar antes de agir e isso pode ser uma força."},
    ],
    "wheel": [
        {"title": "+10 moedas", "message": "Recompensa diária liberada."},
        {"title": "+20 XP", "message": "Seu progresso espiritual avançou."},
        {"title": "Conselho especial", "message": "Evite responder no impulso; espere a emoção baixar."},
    ],
    "intuition": [
        {"title": "Símbolo da Lua", "message": "Confie na percepção, mas não alimente suposições."},
        {"title": "Símbolo da Chave", "message": "A solução aparece quando você formula a pergunta certa."},
    ],
}


async def get_progress(db: AsyncSession, user_id: str) -> GameProgress:
    progress = await db.scalar(select(GameProgress).where(GameProgress.user_id == user_id))
    if not progress:
        progress = GameProgress(user_id=user_id)
        db.add(progress)
        await db.flush()
    return progress


async def get_wallet(db: AsyncSession, user_id: str) -> Wallet:
    wallet = await db.scalar(select(Wallet).where(Wallet.user_id == user_id))
    if not wallet:
        wallet = Wallet(user_id=user_id, balance=0)
        db.add(wallet)
        await db.flush()
    return wallet


@router.get("/progress", response_model=GameProgressOut)
async def progress(current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    item = await get_progress(db, current_user.id)
    await db.commit()
    await db.refresh(item)
    return item


@router.post("/play", response_model=GamePlayOut, status_code=status.HTTP_201_CREATED)
async def play(payload: GamePlayRequest, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    today = datetime.now(TZ).date()
    existing = await db.scalar(select(GamePlay).where(GamePlay.user_id == current_user.id, GamePlay.game_key == payload.game_key, GamePlay.play_date == today))
    if existing:
        raise HTTPException(status_code=409, detail="Este jogo diário já foi utilizado hoje")

    seed = hashlib.sha256(f"{current_user.id}|{today}|{payload.game_key}|{payload.answer or ''}".encode()).hexdigest()
    options = RESULTS[payload.game_key]
    result = options[int(seed[:8], 16) % len(options)]
    xp_earned = 20 if payload.game_key != "wheel" else 15
    coins_earned = 10 if payload.game_key in {"daily-card", "wheel"} else 5

    play_item = GamePlay(
        user_id=current_user.id,
        game_key=payload.game_key,
        play_date=today,
        result=result,
        xp_earned=xp_earned,
        coins_earned=coins_earned,
    )
    db.add(play_item)
    progress_item = await get_progress(db, current_user.id)
    wallet = await get_wallet(db, current_user.id)

    if progress_item.last_played_date == today - timedelta(days=1):
        progress_item.streak += 1
    elif progress_item.last_played_date != today:
        progress_item.streak = 1
    progress_item.last_played_date = today
    progress_item.xp += xp_earned
    progress_item.level = max(1, progress_item.xp // 100 + 1)
    if progress_item.streak >= 7 and "Sequência de 7 dias" not in progress_item.achievements:
        progress_item.achievements = [*progress_item.achievements, "Sequência de 7 dias"]

    wallet.balance += coins_earned
    db.add(WalletTransaction(wallet_id=wallet.id, type=TransactionType.CREDIT, amount=coins_earned, reason=f"Jogo {payload.game_key}"))
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Este jogo diário já foi utilizado hoje") from exc
    await db.refresh(play_item)
    return play_item


@router.get("/history", response_model=list[GamePlayOut])
async def history(current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(GamePlay).where(GamePlay.user_id == current_user.id).order_by(GamePlay.created_at.desc()).limit(100))).all())
