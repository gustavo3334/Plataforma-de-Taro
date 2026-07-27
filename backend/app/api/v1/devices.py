from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.entities import DeviceToken, User, utcnow
from app.schemas.production import DeviceTokenCreate, DeviceTokenOut

router = APIRouter(prefix="/devices", tags=["Dispositivos e push"])


@router.post("", response_model=DeviceTokenOut)
async def register_device(payload: DeviceTokenCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    device = await db.scalar(select(DeviceToken).where(DeviceToken.provider == payload.provider, DeviceToken.token == payload.token))
    if device:
        device.user_id = current_user.id
        device.device_name = payload.device_name
        device.platform = payload.platform
        device.is_active = True
        device.last_seen_at = utcnow()
    else:
        device = DeviceToken(user_id=current_user.id, **payload.model_dump())
        db.add(device)
    await db.commit()
    await db.refresh(device)
    return device


@router.get("", response_model=list[DeviceTokenOut])
async def list_devices(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(DeviceToken).where(DeviceToken.user_id == current_user.id).order_by(DeviceToken.last_seen_at.desc()))
    return list(rows)


@router.delete("/{device_id}", status_code=204)
async def remove_device(device_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    device = await db.get(DeviceToken, device_id)
    if not device or device.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Dispositivo não encontrado")
    device.is_active = False
    await db.commit()
