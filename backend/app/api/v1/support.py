from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.entities import SupportTicket, SupportTicketStatus, User
from app.schemas.api import SupportTicketCreate, SupportTicketOut, SupportTicketUpdate
from app.services.notifications import notify

router = APIRouter(prefix="/support", tags=["Suporte"])


@router.post("/tickets", response_model=SupportTicketOut, status_code=status.HTTP_201_CREATED)
async def create_ticket(payload: SupportTicketCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ticket = SupportTicket(user_id=current_user.id, subject=payload.subject, message=payload.message)
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    return ticket


@router.get("/tickets/me", response_model=list[SupportTicketOut])
async def my_tickets(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(SupportTicket).where(SupportTicket.user_id == current_user.id).order_by(SupportTicket.created_at.desc()))).all())


@router.get("/admin/tickets", response_model=list[SupportTicketOut])
async def admin_tickets(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(SupportTicket).order_by(SupportTicket.created_at.desc()))).all())


@router.patch("/admin/tickets/{ticket_id}", response_model=SupportTicketOut)
async def answer_ticket(ticket_id: str, payload: SupportTicketUpdate, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    ticket = await db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Chamado não encontrado")
    if payload.status:
        try:
            ticket.status = SupportTicketStatus(payload.status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Status inválido") from exc
    if payload.admin_response is not None:
        ticket.admin_response = payload.admin_response
        if not payload.status:
            ticket.status = SupportTicketStatus.RESOLVED
        await notify(db, ticket.user_id, "support", "Seu chamado foi respondido", ticket.admin_response[:300], {"ticket_id": ticket.id})
    await db.commit()
    await db.refresh(ticket)
    return ticket
