from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.entities import Order, OrderStatus, Service, User, utcnow
from app.schemas.api import OrderCreate, OrderOut, OrderResponseUpdate, OrderStatusUpdate
from app.services.notifications import notify
from app.services.storage import resolve_storage_url

router = APIRouter(prefix="/orders", tags=["Pedidos e consultas"])


async def _order_out(order: Order) -> OrderOut:
    data = OrderOut.model_validate(order)
    if data.response_video_url:
        data.response_video_url = await resolve_storage_url(data.response_video_url)
    return data


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def create_order(payload: OrderCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    service = await db.get(Service, payload.service_id)
    if not service or not service.is_active:
        raise HTTPException(status_code=404, detail="Serviço indisponível")
    order = Order(
        user_id=current_user.id,
        service_id=service.id,
        amount_cents=service.price_cents,
        question=payload.question,
        status=OrderStatus.PENDING_PAYMENT,
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return await _order_out(order)


@router.get("/me", response_model=list[OrderOut])
async def my_orders(
    order_status: OrderStatus | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Order).where(Order.user_id == current_user.id).order_by(Order.created_at.desc())
    if order_status:
        query = query.where(Order.status == order_status)
    rows = list((await db.scalars(query)).all())
    return [await _order_out(item) for item in rows]


@router.get("/me/{order_id}", response_model=OrderOut)
async def my_order(order_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.user_id == current_user.id))
    if not order:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    return await _order_out(order)


@router.get("/admin/all", response_model=list[OrderOut])
async def admin_orders(
    order_status: OrderStatus | None = Query(default=None, alias="status"),
    urgent_only: bool = False,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(Order).order_by(Order.created_at.desc())
    if order_status:
        query = query.where(Order.status == order_status)
    if urgent_only:
        query = query.where(Order.deadline_at.is_not(None))
    rows = list((await db.scalars(query)).all())
    return [await _order_out(item) for item in rows]


@router.patch("/admin/{order_id}/status", response_model=OrderOut)
async def update_order_status(
    order_id: str,
    payload: OrderStatusUpdate,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    order.status = payload.status
    order.admin_notes = payload.admin_notes
    if payload.status == OrderStatus.COMPLETED:
        order.completed_at = utcnow()
    await notify(
        db,
        order.user_id,
        "order_status",
        "Atualização no seu atendimento",
        f"Seu pedido agora está com status: {payload.status.value}.",
        {"order_id": order.id, "status": payload.status.value},
    )
    await db.commit()
    await db.refresh(order)
    return await _order_out(order)


@router.patch("/admin/{order_id}/response", response_model=OrderOut)
async def answer_order(
    order_id: str,
    payload: OrderResponseUpdate,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    if payload.response_text is not None:
        order.response_text = payload.response_text
    if payload.response_video_url is not None:
        order.response_video_url = payload.response_video_url
    if payload.mark_completed:
        order.status = OrderStatus.COMPLETED
        order.completed_at = utcnow()
    else:
        order.status = OrderStatus.WAITING_RESPONSE
    await notify(
        db,
        order.user_id,
        "order_response",
        "Sua resposta está disponível",
        "A resposta do seu atendimento já pode ser acessada no aplicativo.",
        {"order_id": order.id},
    )
    await db.commit()
    await db.refresh(order)
    return await _order_out(order)
