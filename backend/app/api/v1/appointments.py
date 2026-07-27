from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.entities import Appointment, AppointmentStatus, Service, User
from app.schemas.api import AppointmentCreate, AppointmentOut, AppointmentStatusUpdate, MessageResponse
from app.services.notifications import notify

router = APIRouter(prefix="/appointments", tags=["Agenda"])
TZ = ZoneInfo("America/Sao_Paulo")
DEFAULT_SLOTS = [time(9, 0), time(10, 0), time(11, 0), time(14, 0), time(15, 0), time(16, 0), time(17, 0)]


@router.get("/availability")
async def availability(appointment_date: str = Query(..., description="YYYY-MM-DD"), db: AsyncSession = Depends(get_db)):
    try:
        parsed = datetime.strptime(appointment_date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Data inválida") from exc
    occupied = set((await db.scalars(select(Appointment.start_time).where(
        Appointment.appointment_date == parsed,
        Appointment.status.in_([AppointmentStatus.SCHEDULED, AppointmentStatus.CONFIRMED]),
    ))).all())
    return {"date": parsed, "slots": [{"time": slot.strftime("%H:%M"), "available": slot not in occupied} for slot in DEFAULT_SLOTS]}


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
async def create_appointment(payload: AppointmentCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if payload.appointment_date < datetime.now(TZ).date():
        raise HTTPException(status_code=400, detail="Não é possível agendar no passado")
    if payload.start_time not in DEFAULT_SLOTS:
        raise HTTPException(status_code=400, detail="Horário indisponível")
    service = await db.get(Service, payload.service_id)
    if not service or not service.is_active:
        raise HTTPException(status_code=404, detail="Serviço não encontrado")
    start_dt = datetime.combine(payload.appointment_date, payload.start_time)
    end_time = (start_dt + timedelta(minutes=service.estimated_minutes)).time()
    item = Appointment(
        user_id=current_user.id,
        service_id=service.id,
        appointment_date=payload.appointment_date,
        start_time=payload.start_time,
        end_time=end_time,
        notes=payload.notes,
    )
    db.add(item)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Este horário acabou de ser reservado") from exc
    await db.refresh(item)
    return item


@router.get("/me", response_model=list[AppointmentOut])
async def my_appointments(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(Appointment).where(Appointment.user_id == current_user.id).order_by(Appointment.appointment_date.desc(), Appointment.start_time.desc()))).all())


@router.delete("/me/{appointment_id}", response_model=MessageResponse)
async def cancel_appointment(appointment_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    item = await db.scalar(select(Appointment).where(Appointment.id == appointment_id, Appointment.user_id == current_user.id))
    if not item:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    if item.status == AppointmentStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="Agendamento já concluído")
    item.status = AppointmentStatus.CANCELLED
    await db.commit()
    return MessageResponse(message="Agendamento cancelado")


@router.get("/admin/all", response_model=list[AppointmentOut])
async def admin_appointments(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(Appointment).order_by(Appointment.appointment_date, Appointment.start_time))).all())


@router.patch("/admin/{appointment_id}/status", response_model=AppointmentOut)
async def admin_update_status(appointment_id: str, payload: AppointmentStatusUpdate, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = await db.get(Appointment, appointment_id)
    if not item:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    item.status = payload.status
    await notify(db, item.user_id, "appointment", "Agenda atualizada", f"Seu agendamento está: {payload.status.value}.", {"appointment_id": item.id})
    await db.commit()
    await db.refresh(item)
    return item
