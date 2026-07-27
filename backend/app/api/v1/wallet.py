from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.entities import LiveGift, LiveSession, TransactionType, User, Wallet, WalletTransaction
from app.schemas.api import GiftRequest, MessageResponse, WalletCreditRequest, WalletOut

router = APIRouter(prefix="/wallet", tags=["Moedas e presentes"])
GIFTS = {"Rosa": 10, "Cristal": 25, "Coroa": 100}


async def get_or_create_wallet(db: AsyncSession, user_id: str) -> Wallet:
    wallet = await db.scalar(select(Wallet).where(Wallet.user_id == user_id))
    if not wallet:
        wallet = Wallet(user_id=user_id, balance=0)
        db.add(wallet)
        await db.commit()
        await db.refresh(wallet)
    return wallet


@router.get("/me", response_model=WalletOut)
async def my_wallet(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await get_or_create_wallet(db, current_user.id)


@router.post("/admin/credit", response_model=WalletOut)
async def credit_wallet(payload: WalletCreditRequest, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    user = await db.get(User, payload.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    wallet = await get_or_create_wallet(db, payload.user_id)
    wallet.balance += payload.amount
    db.add(WalletTransaction(wallet_id=wallet.id, type=TransactionType.CREDIT, amount=payload.amount, reason=payload.reason))
    await db.commit()
    await db.refresh(wallet)
    return wallet


@router.post("/live/{live_id}/gift")
async def send_gift(live_id: str, payload: GiftRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    live = await db.get(LiveSession, live_id)
    if not live:
        raise HTTPException(status_code=404, detail="Live não encontrada")
    coins = GIFTS[payload.gift_name]
    wallet = await get_or_create_wallet(db, current_user.id)
    if wallet.balance < coins:
        raise HTTPException(status_code=409, detail="Saldo de moedas insuficiente")
    wallet.balance -= coins
    gift = LiveGift(live_id=live_id, user_id=current_user.id, gift_name=payload.gift_name, coins=coins)
    db.add(gift)
    await db.flush()
    db.add(WalletTransaction(wallet_id=wallet.id, type=TransactionType.DEBIT, amount=coins, reason=f"Presente {payload.gift_name}", reference_id=gift.id))
    await db.commit()
    return {"message": f"{payload.gift_name} enviado", "coins_spent": coins, "balance": wallet.balance}
