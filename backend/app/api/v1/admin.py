from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_admin
from app.db.session import get_db
from app.models.entities import (
    Content,
    ContentStatus,
    LiveSession,
    LiveStatus,
    Order,
    OrderStatus,
    Payment,
    PaymentStatus,
    Subscription,
    SubscriptionStatus,
    User,
    UserPlan,
    Notification,
)
from app.schemas.api import AdminDashboardOut, MessageResponse, UserOut

router = APIRouter(prefix="/admin", tags=["Administração"])


class UserAdminUpdate(BaseModel):
    plan: UserPlan | None = None
    is_active: bool | None = None
    is_blocked: bool | None = None


class BroadcastNotification(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    message: str = Field(min_length=3, max_length=2000)
    type: str = Field(default="broadcast", max_length=50)
    vip_only: bool = False


@router.get("/dashboard", response_model=AdminDashboardOut)
async def dashboard(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    users_total = await db.scalar(select(func.count()).select_from(User)) or 0
    vip_users = await db.scalar(select(func.count()).select_from(User).where(User.plan == UserPlan.VIP)) or 0
    active_subscriptions = await db.scalar(select(func.count()).select_from(Subscription).where(Subscription.status == SubscriptionStatus.ACTIVE)) or 0
    orders_total = await db.scalar(select(func.count()).select_from(Order)) or 0
    pending_orders = await db.scalar(select(func.count()).select_from(Order).where(Order.status.in_([OrderStatus.PAID, OrderStatus.IN_PROGRESS, OrderStatus.WAITING_RESPONSE]))) or 0
    urgent_orders = await db.scalar(select(func.count()).select_from(Order).where(Order.deadline_at.is_not(None), Order.status != OrderStatus.COMPLETED)) or 0
    revenue_cents = await db.scalar(select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(Payment.status == PaymentStatus.APPROVED)) or 0
    published_contents = await db.scalar(select(func.count()).select_from(Content).where(Content.status == ContentStatus.PUBLISHED)) or 0
    active_lives = await db.scalar(select(func.count()).select_from(LiveSession).where(LiveSession.status == LiveStatus.LIVE)) or 0
    return AdminDashboardOut(
        users_total=users_total,
        vip_users=vip_users,
        active_subscriptions=active_subscriptions,
        orders_total=orders_total,
        pending_orders=pending_orders,
        urgent_orders=urgent_orders,
        revenue_cents=revenue_cents,
        published_contents=published_contents,
        active_lives=active_lives,
    )


@router.get("/users", response_model=list[UserOut])
async def list_users(
    search: str | None = None,
    plan: UserPlan | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(User).order_by(User.created_at.desc()).limit(limit)
    if search:
        query = query.where((User.name.ilike(f"%{search}%")) | (User.email.ilike(f"%{search}%")))
    if plan:
        query = query.where(User.plan == plan)
    return list((await db.scalars(query)).all())


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(user_id: str, payload: UserAdminUpdate, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if user.id == admin.id and payload.is_blocked:
        raise HTTPException(status_code=400, detail="O administrador não pode bloquear a própria conta")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/users/{user_id}", response_model=MessageResponse)
async def deactivate_user(user_id: str, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="O administrador não pode desativar a própria conta")
    user.is_active = False
    await db.commit()
    return MessageResponse(message="Usuário desativado")


@router.post("/notifications/broadcast", response_model=MessageResponse)
async def broadcast_notification(payload: BroadcastNotification, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    query = select(User).where(User.is_active.is_(True), User.is_blocked.is_(False))
    if payload.vip_only:
        query = query.where(User.plan == UserPlan.VIP)
    users = list((await db.scalars(query)).all())
    for user in users:
        db.add(Notification(user_id=user.id, type=payload.type, title=payload.title, message=payload.message, data={}))
    await db.commit()
    return MessageResponse(message=f"Notificação enviada para {len(users)} usuários")
