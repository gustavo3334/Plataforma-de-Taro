from __future__ import annotations

import hmac

from fastapi import APIRouter, Header, HTTPException

from app.core.config import settings
from app.worker import run_maintenance_once, run_once

router = APIRouter(prefix="/cron", tags=["Tarefas agendadas"])


def _authorize(authorization: str | None) -> None:
    secret = settings.cron_secret or ""
    if not secret:
        raise HTTPException(status_code=503, detail="CRON_SECRET não configurado")
    expected = f"Bearer {secret}"
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Cron não autorizado")


@router.get("/outbox", include_in_schema=False)
async def process_outbox(authorization: str | None = Header(default=None)):
    _authorize(authorization)
    count = await run_once()
    return {"ok": True, "processed_events": count}


@router.get("/maintenance", include_in_schema=False)
async def maintenance(authorization: str | None = Header(default=None)):
    _authorize(authorization)
    result = await run_maintenance_once()
    return {"ok": True, "maintenance": result}
