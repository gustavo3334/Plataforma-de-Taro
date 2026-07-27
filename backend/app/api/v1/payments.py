from __future__ import annotations

import secrets
import hashlib
import hmac
import json
import time
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_admin
from app.core.config import settings
from app.db.session import get_db
from app.models.entities import (
    AccessLevel,
    Content,
    ContentPurchase,
    ContentStatus,
    Coupon,
    Order,
    OrderStatus,
    Payment,
    PaymentStatus,
    Service,
    Subscription,
    SubscriptionStatus,
    User,
    UserPlan,
    IdempotencyRecord,
    WebhookEvent,
    utcnow,
)
from app.schemas.api import CheckoutRequest, MessageResponse, PaymentOut, SubscriptionOut
from app.services.notifications import notify
from app.api.v1.coupons import coupon_is_valid
from app.services.mercadopago_service import create_preference, get_payment

router = APIRouter(prefix="/payments", tags=["Pagamentos e assinaturas"])
VIP_PRICE_CENTS = 4990


def validate_mercado_pago_signature(request: Request, data_id: str) -> None:
    secret = settings.mercado_pago_webhook_secret
    if not secret:
        if settings.is_production:
            raise HTTPException(status_code=503, detail="MERCADO_PAGO_WEBHOOK_SECRET não configurado")
        return
    signature = request.headers.get("x-signature", "")
    request_id = request.headers.get("x-request-id", "")
    parts = {}
    for item in signature.split(","):
        if "=" in item:
            key, value = item.split("=", 1)
            parts[key.strip()] = value.strip()
    ts = parts.get("ts")
    received = parts.get("v1")
    if not ts or not received:
        raise HTTPException(status_code=401, detail="Assinatura do webhook ausente")
    try:
        timestamp_value = int(ts)
        timestamp_seconds = timestamp_value / 1000 if timestamp_value > 10_000_000_000 else timestamp_value
        if abs(time.time() - timestamp_seconds) > settings.mercado_pago_webhook_tolerance_seconds:
            raise HTTPException(status_code=401, detail="Webhook expirado")
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Timestamp do webhook inválido") from exc
    manifest_parts = []
    if data_id:
        manifest_parts.append(f"id:{data_id.lower()}")
    if request_id:
        manifest_parts.append(f"request-id:{request_id}")
    manifest_parts.append(f"ts:{ts}")
    manifest = ";".join(manifest_parts) + ";"
    calculated = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received):
        raise HTTPException(status_code=401, detail="Assinatura do webhook inválida")


async def approve_payment(db: AsyncSession, payment: Payment) -> None:
    if payment.status == PaymentStatus.APPROVED:
        return
    payment.status = PaymentStatus.APPROVED
    if payment.coupon_id:
        coupon = await db.get(Coupon, payment.coupon_id)
        if coupon:
            coupon.uses_count += 1
    if payment.content_id:
        content = await db.get(Content, payment.content_id)
        if content:
            existing_purchase = await db.scalar(select(ContentPurchase).where(
                ContentPurchase.user_id == payment.user_id,
                ContentPurchase.content_id == content.id,
            ))
            if not existing_purchase:
                db.add(ContentPurchase(user_id=payment.user_id, content_id=content.id, payment_id=payment.id))
            await notify(db, payment.user_id, "content_purchase", "Conteúdo liberado", f"{content.title} já está disponível.", {"content_id": content.id})
    if payment.order_id:
        order = await db.get(Order, payment.order_id)
        if order:
            order.status = OrderStatus.PAID
            service = await db.get(Service, order.service_id)
            if service and service.is_urgent:
                order.deadline_at = utcnow() + timedelta(hours=1)
            await notify(db, order.user_id, "payment", "Pagamento confirmado", "Seu pedido foi liberado para atendimento.", {"order_id": order.id})
    if payment.subscription_id:
        subscription = await db.get(Subscription, payment.subscription_id)
        if subscription:
            subscription.status = SubscriptionStatus.ACTIVE
            subscription.started_at = utcnow()
            subscription.expires_at = utcnow() + timedelta(days=30)
            user = await db.get(User, subscription.user_id)
            if user:
                user.plan = UserPlan.VIP
                await notify(db, user.id, "subscription", "VIP ativado", "Todos os recursos VIP foram liberados na sua conta.", {})


@router.post("/checkout", response_model=PaymentOut)
async def create_checkout(payload: CheckoutRequest, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    idempotency_key = request.headers.get("Idempotency-Key")
    request_hash = hashlib.sha256(json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
    if idempotency_key:
        existing_key = await db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.user_id == current_user.id,
            IdempotencyRecord.key == idempotency_key[:160],
            IdempotencyRecord.route == "/payments/checkout",
            IdempotencyRecord.expires_at > utcnow(),
        ))
        if existing_key:
            if existing_key.request_hash != request_hash:
                raise HTTPException(status_code=409, detail="Idempotency-Key já utilizada com outro conteúdo")
            payment_id = (existing_key.response_body or {}).get("payment_id")
            payment = await db.get(Payment, payment_id) if payment_id else None
            if payment:
                return payment

    order_id = None
    subscription_id = None
    content_id = None
    amount_cents = 0
    coupon_id = None

    if payload.subscription:
        subscription = Subscription(
            user_id=current_user.id,
            plan=UserPlan.VIP,
            status=SubscriptionStatus.PENDING,
            price_cents=VIP_PRICE_CENTS,
            provider=settings.payment_provider,
        )
        db.add(subscription)
        await db.flush()
        subscription_id = subscription.id
        amount_cents = VIP_PRICE_CENTS
    elif payload.content_id:
        content = await db.get(Content, payload.content_id)
        if not content or content.status != ContentStatus.PUBLISHED:
            raise HTTPException(status_code=404, detail="Conteúdo não encontrado")
        if content.access_level != AccessLevel.PAID or content.price_cents <= 0:
            raise HTTPException(status_code=409, detail="Este conteúdo não exige compra avulsa")
        already = await db.scalar(select(ContentPurchase).where(
            ContentPurchase.user_id == current_user.id,
            ContentPurchase.content_id == content.id,
        ))
        if already:
            raise HTTPException(status_code=409, detail="Conteúdo já adquirido")
        content_id = content.id
        amount_cents = content.price_cents
    elif payload.order_id:
        order = await db.scalar(select(Order).where(Order.id == payload.order_id, Order.user_id == current_user.id))
        if not order:
            raise HTTPException(status_code=404, detail="Pedido não encontrado")
        if order.status != OrderStatus.PENDING_PAYMENT:
            raise HTTPException(status_code=409, detail="Este pedido não está aguardando pagamento")
        order_id = order.id
        amount_cents = order.amount_cents
    else:
        raise HTTPException(status_code=400, detail="Informe um pedido, conteúdo ou selecione assinatura")

    if payload.coupon_code:
        coupon = await db.scalar(select(Coupon).where(Coupon.code == payload.coupon_code.upper()))
        if not coupon or not coupon_is_valid(coupon):
            raise HTTPException(status_code=404, detail="Cupom inválido ou expirado")
        discount = coupon.discount_cents + (amount_cents * coupon.discount_percent // 100)
        amount_cents = max(0, amount_cents - discount)
        coupon_id = coupon.id

    provider_id = f"dev_{secrets.token_hex(8)}"
    payment = Payment(
        user_id=current_user.id,
        order_id=order_id,
        subscription_id=subscription_id,
        content_id=content_id,
        coupon_id=coupon_id,
        provider=settings.payment_provider,
        provider_payment_id=provider_id,
        amount_cents=amount_cents,
        method=payload.method,
        status=PaymentStatus.PENDING,
    )
    db.add(payment)
    await db.flush()

    if settings.payment_provider == "mercadopago":
        title = "Assinatura Keli Kali VIP" if payload.subscription else ("Conteúdo Keli Kali" if payload.content_id else "Consulta Oráculos Keli Kali")
        preference = await create_preference(
            title=title,
            amount_cents=amount_cents,
            payer_email=current_user.email,
            external_reference=payment.id,
        )
        payment.provider_payment_id = str(preference.get("id"))
        payment.checkout_url = preference.get("init_point") or preference.get("sandbox_init_point")
        payment.raw_payload = preference
    else:
        payment.checkout_url = f"{settings.public_base_url}/docs#/Pagamentos%20e%20assinaturas/approve_dev_payment_api_v1_payments_dev__payment_id__approve_post"
        payment.pix_qr_code = f"00020126580014BR.GOV.BCB.PIX0136{provider_id}520400005303986540{amount_cents/100:.2f}5802BR5917ORACULOS KELI KALI6009SAO PAULO62070503***6304DEMO"

    if idempotency_key:
        db.add(IdempotencyRecord(
            user_id=current_user.id, key=idempotency_key[:160], route="/payments/checkout",
            request_hash=request_hash, response_status=200, response_body={"payment_id": payment.id},
            expires_at=utcnow() + timedelta(hours=24),
        ))
    await db.commit()
    await db.refresh(payment)
    return payment


@router.post("/dev/{payment_id}/approve", response_model=PaymentOut)
async def approve_dev_payment(payment_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if settings.payment_provider != "dev":
        raise HTTPException(status_code=404, detail="Rota disponível apenas no modo de desenvolvimento")
    payment = await db.get(Payment, payment_id)
    if not payment or (payment.user_id != current_user.id and current_user.role.value != "admin"):
        raise HTTPException(status_code=404, detail="Pagamento não encontrado")
    await approve_payment(db, payment)
    await db.commit()
    await db.refresh(payment)
    return payment


@router.get("/me", response_model=list[PaymentOut])
async def my_payments(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(Payment).where(Payment.user_id == current_user.id).order_by(Payment.created_at.desc()))).all())


@router.get("/subscriptions/me", response_model=list[SubscriptionOut])
async def my_subscriptions(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(Subscription).where(Subscription.user_id == current_user.id).order_by(Subscription.created_at.desc()))).all())


@router.post("/subscriptions/me/cancel", response_model=MessageResponse)
async def cancel_subscription(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    subscription = await db.scalar(
        select(Subscription).where(Subscription.user_id == current_user.id, Subscription.status == SubscriptionStatus.ACTIVE).order_by(Subscription.created_at.desc())
    )
    if not subscription:
        raise HTTPException(status_code=404, detail="Assinatura ativa não encontrada")
    subscription.status = SubscriptionStatus.CANCELLED
    subscription.cancelled_at = utcnow()
    current_user.plan = UserPlan.FREE
    await db.commit()
    return MessageResponse(message="Assinatura cancelada")


@router.post("/webhook/mercadopago", response_model=MessageResponse)
async def mercado_pago_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    # O payload é armazenado e tratado por provider_payment_id. Em produção, valide a assinatura x-signature.
    payload = await request.json()
    provider_id = str(request.query_params.get("data.id") or payload.get("data", {}).get("id") or payload.get("id") or "")
    if not provider_id:
        return MessageResponse(message="Webhook sem identificador")
    event_key = f"payment:{provider_id}:{payload.get('action') or payload.get('type') or 'update'}"
    existing_event = await db.scalar(select(WebhookEvent).where(
        WebhookEvent.provider == "mercadopago", WebhookEvent.event_key == event_key
    ))
    if existing_event and existing_event.processed:
        return MessageResponse(message="Webhook já processado")
    event = existing_event or WebhookEvent(
        provider="mercadopago", event_key=event_key, event_type=str(payload.get("type") or payload.get("action") or "payment"), payload=payload
    )
    if not existing_event:
        db.add(event)
        await db.flush()
    if settings.payment_provider == "mercadopago":
        validate_mercado_pago_signature(request, provider_id)
    provider_data = await get_payment(provider_id) if settings.payment_provider == "mercadopago" else payload
    external_reference = str(provider_data.get("external_reference") or "")
    payment = await db.get(Payment, external_reference) if external_reference else await db.scalar(
        select(Payment).where(Payment.provider_payment_id == provider_id)
    )
    if payment:
        payment.raw_payload = provider_data
        payment.provider_payment_id = provider_id
        status_value = str(provider_data.get("status", "")).lower()
        if status_value in {"approved", "accredited"}:
            await approve_payment(db, payment)
        elif status_value in {"rejected", "cancelled"}:
            payment.status = PaymentStatus.REJECTED if status_value == "rejected" else PaymentStatus.CANCELLED
        event.processed = True
        event.processed_at = utcnow()
        await db.commit()
    else:
        event.processed = True
        event.processed_at = utcnow()
        await db.commit()
    return MessageResponse(message="Webhook recebido")
