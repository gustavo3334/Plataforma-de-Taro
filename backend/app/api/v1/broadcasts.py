from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_admin
from app.db.session import get_db
from app.models.entities import BroadcastCampaign, CampaignStatus, User, utcnow
from app.schemas.production import BroadcastCreate, BroadcastOut
from app.services.outbox import enqueue_event

router = APIRouter(prefix="/admin/broadcasts", tags=["Admin - campanhas"])


@router.post("", response_model=BroadcastOut, status_code=201)
async def create_broadcast(payload: BroadcastCreate, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    status = CampaignStatus.SCHEDULED if payload.scheduled_at and payload.scheduled_at > utcnow() else CampaignStatus.DRAFT
    campaign = BroadcastCampaign(created_by=admin.id, status=status, **payload.model_dump())
    db.add(campaign)
    await db.flush()
    await db.commit()
    await db.refresh(campaign)
    return campaign


@router.get("", response_model=list[BroadcastOut])
async def list_broadcasts(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(BroadcastCampaign).order_by(BroadcastCampaign.created_at.desc()))
    return list(rows)


@router.post("/{campaign_id}/send", response_model=BroadcastOut)
async def send_broadcast(campaign_id: str, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    campaign = await db.get(BroadcastCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")
    if campaign.status in {CampaignStatus.RUNNING, CampaignStatus.COMPLETED, CampaignStatus.CANCELLED}:
        raise HTTPException(status_code=409, detail="Campanha não pode ser enviada neste estado")
    campaign.status = CampaignStatus.RUNNING
    campaign.started_at = utcnow()
    await enqueue_event(
        db,
        event_type="broadcast.dispatch",
        aggregate_type="broadcast_campaign",
        aggregate_id=campaign.id,
        payload={"campaign_id": campaign.id},
    )
    await db.commit()
    await db.refresh(campaign)
    return campaign


@router.post("/{campaign_id}/cancel", response_model=BroadcastOut)
async def cancel_broadcast(campaign_id: str, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    campaign = await db.get(BroadcastCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")
    if campaign.status == CampaignStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="Campanha já concluída")
    campaign.status = CampaignStatus.CANCELLED
    await db.commit()
    await db.refresh(campaign)
    return campaign
