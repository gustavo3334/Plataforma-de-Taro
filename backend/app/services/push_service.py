from __future__ import annotations

import json
import logging
from pathlib import Path

import anyio

from app.core.config import settings

logger = logging.getLogger("keli.push")
_firebase_app = None


def _firebase_initialize():
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app
    import firebase_admin
    from firebase_admin import credentials

    raw = settings.firebase_credentials_json
    if not raw:
        raise RuntimeError("FIREBASE_CREDENTIALS_JSON não configurado")
    if raw.strip().startswith("{"):
        cred = credentials.Certificate(json.loads(raw))
    else:
        cred = credentials.Certificate(Path(raw))
    _firebase_app = firebase_admin.initialize_app(cred)
    return _firebase_app


def _send_firebase(token: str, title: str, body: str, data: dict[str, str]) -> str:
    _firebase_initialize()
    from firebase_admin import messaging
    message = messaging.Message(
        notification=messaging.Notification(title=title, body=body),
        data={key: str(value) for key, value in data.items()},
        token=token,
    )
    return messaging.send(message)


async def send_push(token: str, title: str, body: str, data: dict | None = None) -> str:
    if settings.push_provider == "local":
        logger.info("PUSH DEV | token=%s | title=%s | body=%s", token[:20], title, body)
        return "local"
    return await anyio.to_thread.run_sync(_send_firebase, token, title, body, data or {})
