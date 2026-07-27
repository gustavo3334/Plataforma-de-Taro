from __future__ import annotations

import base64
import json
import time

from app.core.config import settings


def _dev_token(identity: str, room_name: str, permissions: dict) -> str:
    payload = {"identity": identity, "room": room_name, "permissions": permissions, "iat": int(time.time())}
    return "dev." + base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


def generate_live_token(
    *,
    identity: str,
    name: str,
    room_name: str,
    is_admin: bool,
    can_publish_microphone: bool,
) -> str:
    permissions = {
        "room_join": True,
        "can_subscribe": True,
        "can_publish_camera": is_admin,
        "can_publish_microphone": is_admin or can_publish_microphone,
        "room_admin": is_admin,
    }
    if settings.live_provider == "dev":
        return _dev_token(identity, room_name, permissions)

    try:
        from livekit import api
    except ImportError as exc:
        raise RuntimeError("Instale livekit-api para gerar tokens reais") from exc

    publish_sources = ["camera", "microphone"] if is_admin else (["microphone"] if can_publish_microphone else [])
    grants = api.VideoGrants(
        room_join=True,
        room=room_name,
        can_subscribe=True,
        can_publish=bool(publish_sources),
        can_publish_sources=publish_sources,
        can_publish_data=True,
        room_admin=is_admin,
    )
    return (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity(identity)
        .with_name(name)
        .with_grants(grants)
        .to_jwt()
    )
