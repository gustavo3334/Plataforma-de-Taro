from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.entities import ConsentRecord, DataSubjectRequest, DataRequestType, User, utcnow
from app.schemas.production import ConsentCreate, ConsentOut, DataRequestCreate, DataRequestOut
from app.services.audit import audit
from app.services.storage import resolve_storage_url

router = APIRouter(prefix="/privacy", tags=["LGPD e privacidade"])


async def _request_out(row: DataSubjectRequest) -> DataRequestOut:
    data = DataRequestOut.model_validate(row)
    if data.result_url:
        data.result_url = await resolve_storage_url(data.result_url)
    return data


@router.post("/consents", response_model=ConsentOut, status_code=201)
async def save_consent(payload: ConsentCreate, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    row = ConsentRecord(
        user_id=current_user.id,
        **payload.model_dump(),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    db.add(row)
    await audit(db, action="consent.recorded", resource_type="consent", actor=current_user, request=request, metadata=payload.model_dump())
    await db.commit()
    await db.refresh(row)
    return row


@router.get("/consents", response_model=list[ConsentOut])
async def list_consents(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(ConsentRecord).where(ConsentRecord.user_id == current_user.id).order_by(ConsentRecord.created_at.desc()))
    return list(rows)


@router.post("/requests", response_model=DataRequestOut, status_code=201)
async def create_data_request(payload: DataRequestCreate, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    request_type = DataRequestType(payload.request_type)
    scheduled_for = utcnow() + timedelta(days=settings.account_deletion_grace_days) if request_type == DataRequestType.DELETE else utcnow()
    row = DataSubjectRequest(
        user_id=current_user.id,
        request_type=request_type,
        reason=payload.reason,
        scheduled_for=scheduled_for,
    )
    db.add(row)
    await audit(db, action=f"privacy.{payload.request_type}.requested", resource_type="data_subject_request", actor=current_user, request=request)
    await db.commit()
    await db.refresh(row)
    return await _request_out(row)


@router.get("/requests", response_model=list[DataRequestOut])
async def list_data_requests(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = list(await db.scalars(select(DataSubjectRequest).where(DataSubjectRequest.user_id == current_user.id).order_by(DataSubjectRequest.created_at.desc())))
    return [await _request_out(item) for item in rows]
