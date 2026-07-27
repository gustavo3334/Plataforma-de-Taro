from __future__ import annotations

import asyncio
import uuid


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client, prefix: str = "prod"):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Cliente Produção",
            "email": f"{prefix}-{uuid.uuid4().hex[:8]}@example.com",
            "phone": f"117{uuid.uuid4().int % 100000000:08d}",
            "password": "SenhaForte123!",
            "accepted_terms": True,
            "is_over_18": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json(), _auth_headers(response.json()["access_token"])


def test_idempotency_lgpd_files_devices_and_campaigns(client):
    _, headers = _register(client)

    services = client.get("/api/v1/services", headers=headers).json()
    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={"service_id": services[0]["id"], "question": "Pergunta de teste de idempotência"},
    )
    assert order.status_code == 201

    key = str(uuid.uuid4())
    checkout_payload = {"order_id": order.json()["id"], "method": "pix"}
    first = client.post("/api/v1/payments/checkout", headers={**headers, "Idempotency-Key": key}, json=checkout_payload)
    second = client.post("/api/v1/payments/checkout", headers={**headers, "Idempotency-Key": key}, json=checkout_payload)
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]

    consent = client.post(
        "/api/v1/privacy/consents",
        headers=headers,
        json={"consent_type": "marketing", "version": "1.0", "granted": True},
    )
    assert consent.status_code == 201
    assert client.get("/api/v1/privacy/consents", headers=headers).status_code == 200

    data_request = client.post(
        "/api/v1/privacy/requests",
        headers=headers,
        json={"request_type": "export", "reason": "Quero revisar meus dados"},
    )
    assert data_request.status_code == 201

    device = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"provider": "web", "token": "device-token-" + uuid.uuid4().hex * 2, "device_name": "Chrome", "platform": "web"},
    )
    assert device.status_code == 200

    upload = client.post(
        "/api/v1/files/upload",
        headers=headers,
        data={"purpose": "profile", "is_public": "false"},
        files={"file": ("avatar.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["checksum_sha256"]

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "admin@kelikali.com", "password": "admin123"},
    )
    assert admin_login.status_code == 200
    admin_headers = _auth_headers(admin_login.json()["access_token"])

    campaign = client.post(
        "/api/v1/admin/broadcasts",
        headers=admin_headers,
        json={
            "name": "Campanha de teste",
            "channel": "in_app",
            "title": "Nova mensagem",
            "message": "Conteúdo enviado pelo worker.",
            "audience": "all",
        },
    )
    assert campaign.status_code == 201
    send = client.post(f"/api/v1/admin/broadcasts/{campaign.json()['id']}/send", headers=admin_headers)
    assert send.status_code == 200

    from app.worker import run_once
    assert asyncio.run(run_once()) >= 1

    notifications = client.get("/api/v1/notifications", headers=headers)
    assert notifications.status_code == 200
    assert any(item["message"] == "Conteúdo enviado pelo worker." for item in notifications.json())

    audit = client.get("/api/v1/admin/audit", headers=admin_headers)
    assert audit.status_code == 200
    assert any(item["action"] == "consent.recorded" for item in audit.json())
