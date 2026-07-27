from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_admin
from app.db.session import get_db
from app.models.entities import Service, User
from app.schemas.api import MessageResponse, ServiceCreate, ServiceOut, ServiceUpdate

router = APIRouter(prefix="/services", tags=["Serviços e preços"])


@router.get("", response_model=list[ServiceOut])
async def list_services(category: str | None = None, active_only: bool = True, db: AsyncSession = Depends(get_db)):
    query = select(Service).order_by(Service.price_cents)
    if category:
        query = query.where(Service.category == category)
    if active_only:
        query = query.where(Service.is_active.is_(True))
    return list((await db.scalars(query)).all())


@router.get("/{service_id}", response_model=ServiceOut)
async def get_service(service_id: str, db: AsyncSession = Depends(get_db)):
    item = await db.get(Service, service_id)
    if not item:
        raise HTTPException(status_code=404, detail="Serviço não encontrado")
    return item


@router.post("", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
async def create_service(payload: ServiceCreate, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    if await db.scalar(select(Service).where(Service.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Slug já utilizado")
    item = Service(**payload.model_dump())
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


@router.patch("/{service_id}", response_model=ServiceOut)
async def update_service(service_id: str, payload: ServiceUpdate, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = await db.get(Service, service_id)
    if not item:
        raise HTTPException(status_code=404, detail="Serviço não encontrado")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    await db.commit()
    await db.refresh(item)
    return item


@router.delete("/{service_id}", response_model=MessageResponse)
async def disable_service(service_id: str, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = await db.get(Service, service_id)
    if not item:
        raise HTTPException(status_code=404, detail="Serviço não encontrado")
    item.is_active = False
    await db.commit()
    return MessageResponse(message="Serviço desativado")
