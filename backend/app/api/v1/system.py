from __future__ import annotations

import os
import platform
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.runtime import readiness_snapshot
from app.db.session import get_db
from app.infra.redis import get_redis
from app.models.entities import DeliveryStatus, OutboxEvent

router = APIRouter(prefix="/system", tags=["Sistema"])
STARTED_AT = time.time()


@router.get("/liveness")
async def liveness():
    return {
        "status": "alive",
        "version": settings.app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": round(time.time() - STARTED_AT, 2),
    }


@router.get("/readiness")
async def readiness(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    redis = await get_redis()
    redis_ok = False
    if redis:
        try:
            redis_ok = bool(await redis.ping())
        except Exception:
            redis_ok = False
    pending_outbox = int(await db.scalar(select(func.count(OutboxEvent.id)).where(OutboxEvent.status == DeliveryStatus.PENDING)) or 0)
    data = readiness_snapshot()
    data.update({
        "status": "ready",
        "api_version": settings.app_version,
        "api_prefix": settings.api_v1_prefix,
        "redis_connected": redis_ok,
        "pending_background_events": pending_outbox,
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.system(),
            "pid": os.getpid(),
            "uptime_seconds": round(time.time() - STARTED_AT, 2),
        },
    })
    return data


@router.get("/frontend-config")
async def frontend_config():
    return {
        "api_base_url": settings.api_v1_prefix,
        "uploads_base_url": settings.storage_public_base_url or ("/uploads" if settings.storage_provider == "local" else None),
        "livekit_url": settings.livekit_url if settings.live_provider == "livekit" else None,
        "environment": settings.environment,
        "payment_provider": settings.payment_provider,
        "ai_provider": settings.ai_provider,
        "live_provider": settings.live_provider,
        "storage_provider": settings.storage_provider,
        "push_provider": settings.push_provider,
        "whatsapp_provider": settings.whatsapp_provider,
        "google_enabled": bool(settings.google_client_id),
        "google_client_id": settings.google_client_id,
        "apple_enabled": bool(settings.apple_client_id),
        "apple_client_id": settings.apple_client_id,
        "apple_redirect_uri": settings.frontend_public_url,
        "max_upload_mb": settings.max_upload_mb,
    }


@router.get("/metrics", include_in_schema=False)
async def metrics(db: AsyncSession = Depends(get_db)):
    pending = int(await db.scalar(select(func.count(OutboxEvent.id)).where(OutboxEvent.status == DeliveryStatus.PENDING)) or 0)
    failed = int(await db.scalar(select(func.count(OutboxEvent.id)).where(OutboxEvent.status == DeliveryStatus.FAILED)) or 0)
    body = "\n".join([
        "# HELP keli_uptime_seconds API uptime in seconds",
        "# TYPE keli_uptime_seconds gauge",
        f"keli_uptime_seconds {time.time() - STARTED_AT:.3f}",
        "# HELP keli_outbox_pending Pending background events",
        "# TYPE keli_outbox_pending gauge",
        f"keli_outbox_pending {pending}",
        "# HELP keli_outbox_failed Failed background events",
        "# TYPE keli_outbox_failed gauge",
        f"keli_outbox_failed {failed}",
        "",
    ])
    return Response(content=body, media_type="text/plain; version=0.0.4")
