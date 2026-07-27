from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_admin
from app.core.security import decode_token
from app.core.config import settings
from app.db.session import SessionLocal, get_db
from app.models.entities import (
    LiveChatMessage,
    LiveSession,
    LiveSpeakRequest,
    LiveStatus,
    Notification,
    SpeakRequestStatus,
    User,
    UserPlan,
    UserRole,
    utcnow,
)
from app.realtime.manager import live_manager
from app.schemas.api import LiveCreate, LiveJoinResponse, LiveOut, MessageResponse, SpeakDecisionRequest, SpeakRequestOut
from app.services.livekit_service import generate_live_token

router = APIRouter(prefix="/live", tags=["Live interna"])


def room_slug(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")[:60] or "live"
    return f"{slug}-{int(datetime.now(timezone.utc).timestamp())}"


@router.get("/active", response_model=LiveOut | None)
async def active_live(db: AsyncSession = Depends(get_db)):
    return await db.scalar(select(LiveSession).where(LiveSession.status == LiveStatus.LIVE).order_by(LiveSession.started_at.desc()))


@router.get("/history", response_model=list[LiveOut])
async def live_history(db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(LiveSession).where(LiveSession.status == LiveStatus.ENDED).order_by(LiveSession.ended_at.desc()).limit(100))).all())


@router.post("/admin", response_model=LiveOut, status_code=status.HTTP_201_CREATED)
async def create_live(payload: LiveCreate, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = LiveSession(
        created_by=admin.id,
        room_name=room_slug(payload.title),
        title=payload.title,
        description=payload.description,
        vip_only=payload.vip_only,
        scheduled_at=payload.scheduled_at,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


@router.post("/admin/{live_id}/start", response_model=LiveJoinResponse)
async def start_live(live_id: str, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = await db.get(LiveSession, live_id)
    if not item:
        raise HTTPException(status_code=404, detail="Live não encontrada")
    other = await db.scalar(select(LiveSession).where(LiveSession.status == LiveStatus.LIVE, LiveSession.id != live_id))
    if other:
        raise HTTPException(status_code=409, detail="Já existe outra live em andamento")
    item.status = LiveStatus.LIVE
    item.started_at = utcnow()
    users = list((await db.scalars(select(User).where(User.is_active.is_(True), User.is_blocked.is_(False)))).all())
    for user in users:
        db.add(Notification(user_id=user.id, type="live", title="Keli Kali está ao vivo", message=item.title, data={"live_id": item.id}))
    await db.commit()
    await db.refresh(item)
    token = generate_live_token(identity=admin.id, name=admin.name, room_name=item.room_name, is_admin=True, can_publish_microphone=True)
    return LiveJoinResponse(
        live=item,
        token=token,
        server_url=settings.livekit_url,
        can_publish_camera=True,
        can_publish_microphone=True,
    )


@router.post("/admin/{live_id}/end", response_model=LiveOut)
async def end_live(live_id: str, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = await db.get(LiveSession, live_id)
    if not item:
        raise HTTPException(status_code=404, detail="Live não encontrada")
    item.status = LiveStatus.ENDED
    item.ended_at = utcnow()
    await db.commit()
    await db.refresh(item)
    await live_manager.broadcast(live_id, {"type": "live_ended", "live_id": live_id})
    return item


@router.post("/{live_id}/join", response_model=LiveJoinResponse)
async def join_live(live_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    item = await db.get(LiveSession, live_id)
    if not item or item.status != LiveStatus.LIVE:
        raise HTTPException(status_code=404, detail="Live não está disponível")
    if item.vip_only and current_user.plan != UserPlan.VIP and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Live exclusiva para clientes VIP")
    speak = await db.scalar(select(LiveSpeakRequest).where(LiveSpeakRequest.live_id == live_id, LiveSpeakRequest.user_id == current_user.id))
    can_mic = bool(speak and speak.status == SpeakRequestStatus.APPROVED)
    is_admin = current_user.role == UserRole.ADMIN
    token = generate_live_token(
        identity=current_user.id,
        name=current_user.name,
        room_name=item.room_name,
        is_admin=is_admin,
        can_publish_microphone=can_mic,
    )
    return LiveJoinResponse(
        live=item,
        token=token,
        server_url=settings.livekit_url,
        can_publish_camera=is_admin,
        can_publish_microphone=is_admin or can_mic,
    )


@router.post("/{live_id}/request-speak", response_model=SpeakRequestOut)
async def request_speak(live_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    live = await db.get(LiveSession, live_id)
    if not live or live.status != LiveStatus.LIVE:
        raise HTTPException(status_code=404, detail="Live não disponível")
    item = await db.scalar(select(LiveSpeakRequest).where(LiveSpeakRequest.live_id == live_id, LiveSpeakRequest.user_id == current_user.id))
    if item:
        item.status = SpeakRequestStatus.PENDING
        item.requested_at = utcnow()
        item.decided_at = None
    else:
        item = LiveSpeakRequest(live_id=live_id, user_id=current_user.id)
        db.add(item)
    await db.commit()
    await db.refresh(item)
    await live_manager.broadcast(live_id, {"type": "speak_request", "request_id": item.id, "user_id": current_user.id, "name": current_user.name})
    return item


@router.get("/admin/{live_id}/speak-requests", response_model=list[SpeakRequestOut])
async def list_speak_requests(live_id: str, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(LiveSpeakRequest).where(LiveSpeakRequest.live_id == live_id).order_by(LiveSpeakRequest.requested_at.desc()))).all())


@router.patch("/admin/speak-requests/{request_id}", response_model=SpeakRequestOut)
async def decide_speak_request(
    request_id: str,
    payload: SpeakDecisionRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(LiveSpeakRequest, request_id)
    if not item:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    item.status = SpeakRequestStatus.APPROVED if payload.approved else SpeakRequestStatus.REJECTED
    item.decided_at = utcnow()
    await db.commit()
    await db.refresh(item)
    await live_manager.broadcast(item.live_id, {"type": "speak_decision", "user_id": item.user_id, "approved": payload.approved})
    return item


@router.post("/{live_id}/like")
async def like_live(live_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    item = await db.get(LiveSession, live_id)
    if not item or item.status != LiveStatus.LIVE:
        raise HTTPException(status_code=404, detail="Live não disponível")
    item.likes_count += 1
    await db.commit()
    await live_manager.broadcast(live_id, {"type": "like", "likes_count": item.likes_count, "user_id": current_user.id})
    return {"likes_count": item.likes_count}


@router.websocket("/{live_id}/chat")
async def live_chat(websocket: WebSocket, live_id: str, token: str = Query(...)):
    try:
        payload = decode_token(token, expected_type="access")
    except ValueError:
        await websocket.close(code=4401)
        return
    async with SessionLocal() as db:
        user = await db.get(User, payload["sub"])
        live = await db.get(LiveSession, live_id)
        if not user or not live or live.status != LiveStatus.LIVE or user.is_blocked:
            await websocket.close(code=4403)
            return
        await live_manager.connect(live_id, websocket)
        await live_manager.broadcast(live_id, {"type": "presence", "online": live_manager.count(live_id)})
        try:
            while True:
                data = await websocket.receive_json()
                message = str(data.get("message", "")).strip()[:1000]
                if not message:
                    continue
                item = LiveChatMessage(live_id=live_id, user_id=user.id, message=message)
                db.add(item)
                await db.commit()
                await live_manager.broadcast(
                    live_id,
                    {"type": "message", "id": item.id, "user_id": user.id, "name": user.name, "message": message, "created_at": item.created_at.isoformat()},
                )
        except WebSocketDisconnect:
            live_manager.disconnect(live_id, websocket)
            await live_manager.broadcast(live_id, {"type": "presence", "online": live_manager.count(live_id)})
