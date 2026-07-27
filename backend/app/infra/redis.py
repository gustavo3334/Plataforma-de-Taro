from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import settings

logger = logging.getLogger("keli.redis")

_client = None


async def get_redis():
    global _client
    if not settings.redis_url:
        return None
    if _client is not None:
        return _client
    try:
        from redis.asyncio import Redis
        _client = Redis.from_url(settings.redis_url, encoding="utf-8", decode_responses=True)
        await _client.ping()
        return _client
    except Exception:
        logger.exception("Redis indisponível; usando fallback em memória")
        _client = None
        return None


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def cache_get(key: str) -> Any | None:
    client = await get_redis()
    if not client:
        return None
    raw = await client.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


async def cache_set(key: str, value: Any, ttl: int | None = None) -> None:
    client = await get_redis()
    if not client:
        return
    await client.set(key, json.dumps(value, ensure_ascii=False, default=str), ex=ttl or settings.cache_ttl_seconds)


async def cache_delete(*keys: str) -> None:
    client = await get_redis()
    if client and keys:
        await client.delete(*keys)
