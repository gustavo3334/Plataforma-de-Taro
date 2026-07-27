from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import (
    admin,
    audit,
    broadcasts,
    ai,
    astrology,
    appointments,
    auth,
    content_progress,
    catalog,
    community,
    coupons,
    cron,
    contents,
    devices,
    files,
    daily,
    games,
    health,
    live,
    notifications,
    orders,
    payments,
    privacy,
    support,
    system,
    tarot,
    users,
    wallet,
    webhooks,
)
from app.core.config import settings
from app.core.runtime import SecurityHeadersMiddleware, configure_logging, validate_production_settings
from app.db.init_db import create_tables, seed_data
from app.infra.redis import close_redis, get_redis


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    validate_production_settings()
    if settings.auto_create_tables:
        await create_tables()
    if settings.auto_seed:
        await seed_data()
    await get_redis()
    yield
    await close_redis()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Backend do aplicativo Oráculos com Keli Kali: autenticação, VIP, jornada diária, consultas, conteúdos, Tarot, IA, comunidade, pagamentos e LiveKit.",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if settings.storage_provider == "local" and settings.upload_dir.exists():
    app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
if settings.frontend_dir.exists():
    app.mount("/app", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Dados inválidos", "errors": exc.errors()})


@app.get("/", include_in_schema=False)
async def root():
    if settings.frontend_dir.exists():
        return RedirectResponse(url="/app/")
    return {"message": settings.app_name, "docs": "/docs", "health": f"{settings.api_v1_prefix}/health"}


for router in [
    health.router,
    auth.router,
    users.router,
    daily.router,
    astrology.router,
    games.router,
    catalog.router,
    orders.router,
    payments.router,
    coupons.router,
    cron.router,
    appointments.router,
    contents.router,
    content_progress.router,
    tarot.router,
    ai.router,
    community.router,
    notifications.router,
    live.router,
    wallet.router,
    support.router,
    files.router,
    devices.router,
    privacy.router,
    webhooks.router,
    broadcasts.router,
    audit.router,
    system.router,
    admin.router,
]:
    app.include_router(router, prefix=settings.api_v1_prefix)
