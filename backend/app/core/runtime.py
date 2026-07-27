from __future__ import annotations

import json
import logging
import secrets
import time
import uuid
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Deque

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.infra.redis import get_redis

logger = logging.getLogger("keli.runtime")
_memory_hits: dict[str, Deque[float]] = defaultdict(deque)


def configure_logging() -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(level=level, format="%(message)s")


def _json_log(event: str, **payload) -> None:
    logger.info(json.dumps({"event": event, "timestamp": datetime.now(timezone.utc).isoformat(), **payload}, ensure_ascii=False, default=str))


async def _rate_limit(key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
    if not settings.rate_limit_enabled or limit <= 0:
        return True, limit
    redis = await get_redis()
    if redis:
        bucket = f"ratelimit:{key}:{int(time.time() // window_seconds)}"
        count = await redis.incr(bucket)
        if count == 1:
            await redis.expire(bucket, window_seconds + 2)
        return count <= limit, max(0, limit - count)

    now = time.monotonic()
    queue = _memory_hits[key]
    while queue and queue[0] <= now - window_seconds:
        queue.popleft()
    if len(queue) >= limit:
        return False, 0
    queue.append(now)
    return True, max(0, limit - len(queue))


class ProductionMiddleware(BaseHTTPMiddleware):
    """Request correlation, throttling, audit-friendly logs and security headers."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path
        auth_path = path.startswith(f"{settings.api_v1_prefix}/auth/")
        limit = settings.auth_rate_limit_per_minute if auth_path else settings.rate_limit_per_minute
        allowed, remaining = await _rate_limit(f"{client_ip}:{path if auth_path else 'global'}", limit)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Muitas requisições. Aguarde e tente novamente.", "request_id": request_id},
                headers={"Retry-After": "60", "X-Request-ID": request_id},
            )

        try:
            response: Response = await call_next(request)
        except Exception:
            _json_log("request.error", request_id=request_id, method=request.method, path=path, client_ip=client_ip)
            logger.exception("Unhandled request error")
            raise

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-ms"] = f"{elapsed_ms:.2f}"
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
        response.headers["Cross-Origin-Resource-Policy"] = "cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob: https:; media-src 'self' blob: https:; "
            "connect-src 'self' ws: wss: https:; script-src 'self' 'unsafe-inline' https:; "
            "style-src 'self' 'unsafe-inline' https:; frame-ancestors 'self'"
        )
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"

        _json_log(
            "request.completed",
            request_id=request_id,
            method=request.method,
            path=path,
            status=response.status_code,
            elapsed_ms=elapsed_ms,
            client_ip=client_ip,
        )
        return response


# Compatibility alias used by earlier project versions.
SecurityHeadersMiddleware = ProductionMiddleware


@dataclass(slots=True)
class ProviderReadiness:
    name: str
    mode: str
    configured: bool
    detail: str


def validate_production_settings() -> None:
    if not settings.is_production:
        return
    errors: list[str] = []
    if settings.secret_key.startswith("CHANGE-ME") or len(settings.secret_key) < 48:
        errors.append("SECRET_KEY precisa ter pelo menos 48 caracteres aleatórios")
    if settings.default_admin_password == "admin123" or len(settings.default_admin_password) < 12:
        errors.append("DEFAULT_ADMIN_PASSWORD precisa ser alterada e ter pelo menos 12 caracteres")
    if settings.database_url.startswith("sqlite"):
        errors.append("DATABASE_URL de produção deve usar PostgreSQL")
    if settings.debug:
        errors.append("DEBUG deve ser false em produção")
    if "*" in settings.cors_origins:
        errors.append("CORS_ORIGINS não pode usar * em produção")
    if not settings.redis_url:
        errors.append("REDIS_URL precisa ser configurada em produção")
    if settings.storage_provider != "s3":
        errors.append("STORAGE_PROVIDER de produção deve usar s3/R2")
    elif not all([settings.s3_endpoint_url, settings.s3_access_key_id, settings.s3_secret_access_key, settings.s3_bucket]):
        errors.append("Endpoint e credenciais S3/R2 precisam ser configurados")
    if settings.email_provider != "smtp" or not all([settings.smtp_host, settings.smtp_from_email]):
        errors.append("SMTP precisa ser configurado para recuperação e verificação de conta")
    if settings.payment_provider != "mercadopago" or not all([settings.mercado_pago_access_token, settings.mercado_pago_webhook_secret]):
        errors.append("Mercado Pago precisa estar configurado em produção")
    if settings.live_provider != "livekit" or not all([settings.livekit_url, settings.livekit_api_key, settings.livekit_api_secret]):
        errors.append("LiveKit precisa estar configurado em produção")
    if settings.ai_provider != "openai" or not settings.openai_api_key:
        errors.append("OpenAI precisa estar configurada para a IA Keli em produção")
    if settings.push_provider != "firebase" or not settings.firebase_credentials_json:
        errors.append("Firebase precisa estar configurado para push em produção")
    if settings.whatsapp_provider != "meta" or not all([settings.whatsapp_phone_number_id, settings.whatsapp_access_token, settings.whatsapp_verify_token]):
        errors.append("WhatsApp Cloud API precisa estar configurada em produção")
    if not settings.cron_secret or len(settings.cron_secret) < 32:
        errors.append("CRON_SECRET precisa ter pelo menos 32 caracteres")
    if not settings.public_base_url.startswith("https://"):
        errors.append("PUBLIC_BASE_URL precisa usar HTTPS em produção")
    if errors:
        raise RuntimeError("Configuração de produção insegura: " + "; ".join(errors))


def readiness_snapshot() -> dict:
    providers = [
        ProviderReadiness("database", "postgresql" if settings.database_url.startswith("postgresql") else "sqlite", True, "Banco principal configurado"),
        ProviderReadiness("redis", "redis" if settings.redis_url else "memory", bool(settings.redis_url) or not settings.is_production, "Cache, locks e rate limiting"),
        ProviderReadiness("payments", settings.payment_provider, settings.payment_provider == "dev" or bool(settings.mercado_pago_access_token and settings.mercado_pago_webhook_secret), "Mercado Pago ou simulador local"),
        ProviderReadiness("ai", settings.ai_provider, settings.ai_provider == "local" or bool(settings.openai_api_key), "Motor contextual ou OpenAI"),
        ProviderReadiness("live", settings.live_provider, settings.live_provider == "dev" or bool(settings.livekit_url and settings.livekit_api_key and settings.livekit_api_secret), "LiveKit/WebRTC"),
        ProviderReadiness("storage", settings.storage_provider, settings.storage_provider == "local" or bool(settings.s3_access_key_id and settings.s3_secret_access_key and settings.s3_bucket), "Local ou S3/R2"),
        ProviderReadiness("email", settings.email_provider, settings.email_provider == "console" or bool(settings.smtp_host and settings.smtp_from_email), "Console local ou SMTP"),
        ProviderReadiness("push", settings.push_provider, settings.push_provider == "local" or bool(settings.firebase_credentials_json), "Notificação interna ou Firebase"),
        ProviderReadiness("whatsapp", settings.whatsapp_provider, settings.whatsapp_provider == "local" or bool(settings.whatsapp_phone_number_id and settings.whatsapp_access_token), "Fila local ou Meta Cloud API"),
        ProviderReadiness("google_oauth", "google", bool(settings.google_client_id), "Login Google oficial" if settings.google_client_id else "Opcional não configurado"),
        ProviderReadiness("apple_oauth", "apple", bool(settings.apple_client_id), "Login Apple oficial" if settings.apple_client_id else "Opcional não configurado"),
    ]
    core_names = {"database", "redis", "payments", "ai", "live", "storage", "email", "push", "whatsapp"}
    return {
        "environment": settings.environment,
        "ready_for_local_use": all(p.configured for p in providers if p.name in core_names),
        "ready_for_production": settings.is_production and all(p.configured for p in providers if p.name in core_names),
        "providers": [asdict(p) for p in providers],
        "request_nonce": secrets.token_hex(6),
    }
