from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.entities import Coupon, User
from app.schemas.api import CouponCreate, CouponOut, MessageResponse

router = APIRouter(prefix="/coupons", tags=["Cupons"])


def coupon_is_valid(coupon: Coupon) -> bool:
    if not coupon.is_active:
        return False
    if coupon.expires_at:
        expires = coupon.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires <= datetime.now(timezone.utc):
            return False
    if coupon.max_uses is not None and coupon.uses_count >= coupon.max_uses:
        return False
    return True


@router.get("/validate/{code}", response_model=CouponOut)
async def validate_coupon(code: str, _: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    coupon = await db.scalar(select(Coupon).where(Coupon.code == code.upper()))
    if not coupon or not coupon_is_valid(coupon):
        raise HTTPException(status_code=404, detail="Cupom inválido ou expirado")
    return coupon


@router.get("/admin", response_model=list[CouponOut])
async def list_coupons(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(Coupon).order_by(Coupon.created_at.desc()))).all())


@router.post("/admin", response_model=CouponOut, status_code=status.HTTP_201_CREATED)
async def create_coupon(payload: CouponCreate, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    code = payload.code.upper()
    if await db.scalar(select(Coupon).where(Coupon.code == code)):
        raise HTTPException(status_code=409, detail="Código já cadastrado")
    if payload.discount_percent == 0 and payload.discount_cents == 0:
        raise HTTPException(status_code=400, detail="Informe um desconto")
    coupon = Coupon(**payload.model_dump(exclude={"code"}), code=code)
    db.add(coupon)
    await db.commit()
    await db.refresh(coupon)
    return coupon


@router.delete("/admin/{coupon_id}", response_model=MessageResponse)
async def disable_coupon(coupon_id: str, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    coupon = await db.get(Coupon, coupon_id)
    if not coupon:
        raise HTTPException(status_code=404, detail="Cupom não encontrado")
    coupon.is_active = False
    await db.commit()
    return MessageResponse(message="Cupom desativado")
