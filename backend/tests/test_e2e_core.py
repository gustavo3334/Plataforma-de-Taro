from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_complete_client_and_admin_flow(client: TestClient):
    email = f"cliente-{uuid.uuid4().hex[:8]}@example.com"
    register = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Cliente Teste",
            "email": email,
            "phone": f"119{uuid.uuid4().int % 100000000:08d}",
            "password": "SenhaForte123!",
            "accepted_terms": True,
            "is_over_18": True,
        },
    )
    assert register.status_code == 201, register.text
    client_token = register.json()["access_token"]
    headers = auth_headers(client_token)

    daily = client.get("/api/v1/daily/today", headers=headers)
    assert daily.status_code == 200
    assert daily.json()["energy_used"] is False

    energy = client.post("/api/v1/daily/energy", headers=headers)
    assert energy.status_code == 200
    question = client.post(
        "/api/v1/daily/question",
        headers=headers,
        json={"question": "Quais energias cercam minha vida amorosa hoje?"},
    )
    assert question.status_code == 200
    assert question.json()["question_used"] is True
    repeated_energy = client.post("/api/v1/daily/energy", headers=headers)
    assert repeated_energy.status_code == 200
    assert repeated_energy.json()["energy_result"] == energy.json()["energy_result"]

    services = client.get("/api/v1/services", headers=headers)
    assert services.status_code == 200
    assert len(services.json()) >= 10
    urgent = next(item for item in services.json() if item["is_urgent"])

    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={"service_id": urgent["id"], "question": "Ele ainda pensa em mim?"},
    )
    assert order.status_code == 201, order.text
    order_id = order.json()["id"]

    checkout = client.post(
        "/api/v1/payments/checkout",
        headers=headers,
        json={"order_id": order_id, "method": "pix"},
    )
    assert checkout.status_code == 200, checkout.text
    payment_id = checkout.json()["id"]
    approved = client.post(f"/api/v1/payments/dev/{payment_id}/approve", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    vip_checkout = client.post(
        "/api/v1/payments/checkout",
        headers=headers,
        json={"subscription": True, "method": "pix"},
    )
    assert vip_checkout.status_code == 200
    vip_payment_id = vip_checkout.json()["id"]
    assert client.post(f"/api/v1/payments/dev/{vip_payment_id}/approve", headers=headers).status_code == 200

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["plan"] == "vip"

    tarot = client.post(
        "/api/v1/tarot/readings",
        headers=headers,
        json={"question": "Quais energias cercam meu relacionamento?", "spread": "love", "deck": "tarot"},
    )
    assert tarot.status_code == 201, tarot.text
    assert len(tarot.json()["cards"]) >= 1

    conversation = client.post(
        "/api/v1/ai/conversations",
        headers=headers,
        json={"title": "Conversa de teste"},
    )
    assert conversation.status_code == 201
    conversation_id = conversation.json()["id"]
    messages = client.post(
        f"/api/v1/ai/conversations/{conversation_id}/messages",
        headers=headers,
        json={"message": "Me dê um conselho para organizar meus caminhos."},
    )
    assert messages.status_code == 200
    assert any(item["role"] == "assistant" for item in messages.json())

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "admin@kelikali.com", "password": "admin123"},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_headers = auth_headers(admin_login.json()["access_token"])

    dashboard = client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert dashboard.status_code == 200
    assert dashboard.json()["users_total"] >= 2

    live = client.post(
        "/api/v1/live/admin",
        headers=admin_headers,
        json={"title": "Live de teste", "description": "Transmissão interna", "vip_only": False},
    )
    assert live.status_code == 201
    live_id = live.json()["id"]
    started = client.post(f"/api/v1/live/admin/{live_id}/start", headers=admin_headers)
    assert started.status_code == 200
    assert started.json()["can_publish_camera"] is True

    joined = client.post(f"/api/v1/live/{live_id}/join", headers=headers)
    assert joined.status_code == 200
    assert joined.json()["can_publish_camera"] is False
    assert client.post(f"/api/v1/live/{live_id}/request-speak", headers=headers).status_code == 200
    assert client.post(f"/api/v1/live/admin/{live_id}/end", headers=admin_headers).status_code == 200


def _register_user(client: TestClient, prefix: str):
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": f"Usuário {prefix}",
            "email": email,
            "phone": f"118{uuid.uuid4().int % 100000000:08d}",
            "password": "SenhaForte123!",
            "accepted_terms": True,
            "is_over_18": True,
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()
    return data["user"], auth_headers(data["access_token"])


def _upgrade_vip(client: TestClient, headers: dict[str, str]):
    checkout = client.post(
        "/api/v1/payments/checkout",
        headers=headers,
        json={"subscription": True, "method": "pix"},
    )
    assert checkout.status_code == 200, checkout.text
    approved = client.post(
        f"/api/v1/payments/dev/{checkout.json()['id']}/approve",
        headers=headers,
    )
    assert approved.status_code == 200, approved.text


def test_extended_modules_and_access_controls(client: TestClient):
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "admin@kelikali.com", "password": "admin123"},
    )
    assert admin_login.status_code == 200
    admin_headers = auth_headers(admin_login.json()["access_token"])

    free_user, free_headers = _register_user(client, "free")
    second_user, second_headers = _register_user(client, "second")

    # VIP-only routes must be protected server-side.
    assert client.get("/api/v1/games/progress", headers=free_headers).status_code == 403
    assert client.get("/api/v1/community/feed", headers=free_headers).status_code == 403

    # Admin publishes free, VIP and paid content; visibility changes according to access.
    content_payloads = [
        ("Conteúdo gratuito", "free", 0),
        ("Conteúdo VIP", "vip", 0),
        ("Conteúdo pago", "paid", 1900),
    ]
    created_contents = []
    for title, access_level, price_cents in content_payloads:
        response = client.post(
            "/api/v1/contents/admin",
            headers=admin_headers,
            json={
                "title": title,
                "description": f"Descrição completa para {title}",
                "content_type": "video",
                "category": "Espiritualidade",
                "access_level": access_level,
                "price_cents": price_cents,
                "file_url": f"/uploads/{title.lower().replace(' ', '-')}.mp4",
                "status": "published",
                "is_featured": False,
            },
        )
        assert response.status_code == 201, response.text
        created_contents.append(response.json())

    content_list = client.get("/api/v1/contents", headers=free_headers)
    assert content_list.status_code == 200
    by_title = {item["title"]: item for item in content_list.json()}
    assert by_title["Conteúdo gratuito"]["has_access"] is True
    assert by_title["Conteúdo VIP"]["has_access"] is False
    assert by_title["Conteúdo pago"]["has_access"] is False
    assert by_title["Conteúdo VIP"]["file_url"] == ""

    _upgrade_vip(client, free_headers)
    content_list = client.get("/api/v1/contents", headers=free_headers).json()
    by_title = {item["title"]: item for item in content_list}
    assert by_title["Conteúdo VIP"]["has_access"] is True

    paid_content = next(item for item in created_contents if item["access_level"] == "paid")
    paid_checkout = client.post(
        "/api/v1/payments/checkout",
        headers=free_headers,
        json={"content_id": paid_content["id"], "method": "pix"},
    )
    assert paid_checkout.status_code == 200, paid_checkout.text
    assert client.post(
        f"/api/v1/payments/dev/{paid_checkout.json()['id']}/approve",
        headers=free_headers,
    ).status_code == 200
    acquired = client.get(f"/api/v1/contents/{paid_content['id']}", headers=free_headers)
    assert acquired.status_code == 200
    assert acquired.json()["has_access"] is True

    progress = client.put(
        f"/api/v1/content-progress/{paid_content['id']}",
        headers=free_headers,
        json={"progress_percent": 45, "is_favorite": True},
    )
    assert progress.status_code == 200, progress.text
    assert progress.json()["progress_percent"] == 45

    # Agenda rejects a duplicate slot for two different users.
    services = client.get("/api/v1/services", headers=free_headers).json()
    service_id = services[0]["id"]
    from datetime import date, timedelta
    future_date = (date.today() + timedelta(days=10)).isoformat()
    appointment_payload = {
        "service_id": service_id,
        "appointment_date": future_date,
        "start_time": "10:00:00",
        "notes": "Agendamento de teste",
    }
    first_appointment = client.post("/api/v1/appointments", headers=free_headers, json=appointment_payload)
    assert first_appointment.status_code == 201, first_appointment.text
    duplicate = client.post("/api/v1/appointments", headers=second_headers, json=appointment_payload)
    assert duplicate.status_code == 409, duplicate.text
    assert client.delete(
        f"/api/v1/appointments/me/{first_appointment.json()['id']}",
        headers=free_headers,
    ).status_code == 200

    # VIP games, wallet and community work after upgrade.
    game = client.post(
        "/api/v1/games/play",
        headers=free_headers,
        json={"game_key": "daily-card", "answer": "intuição"},
    )
    assert game.status_code == 201, game.text
    assert game.json()["coins_earned"] > 0
    wallet = client.get("/api/v1/wallet/me", headers=free_headers)
    assert wallet.status_code == 200
    assert wallet.json()["balance"] >= game.json()["coins_earned"]

    post = client.post(
        "/api/v1/community/posts",
        headers=free_headers,
        json={"text": "Minha primeira publicação na comunidade."},
    )
    assert post.status_code == 201, post.text
    post_id = post.json()["id"]
    liked = client.post(f"/api/v1/community/posts/{post_id}/like", headers=free_headers)
    assert liked.status_code == 200
    assert liked.json()["liked_by_me"] is True
    comment = client.post(
        f"/api/v1/community/posts/{post_id}/comments",
        headers=free_headers,
        json={"text": "Comentário de teste"},
    )
    assert comment.status_code == 201

    # Astrology, support and notification workflow.
    astrology = client.put(
        "/api/v1/astrology/me",
        headers=free_headers,
        json={
            "birth_date": "1995-08-15",
            "birth_time": "14:30:00",
            "birth_city": "São Paulo",
            "moon_sign": "Peixes",
            "ascendant": "Libra",
            "chart_data": {"source": "test"},
        },
    )
    assert astrology.status_code == 200, astrology.text
    assert astrology.json()["sun_sign"]
    compatibility = client.post(
        "/api/v1/astrology/compatibility",
        headers=free_headers,
        json={"first_sign": "Leão", "second_sign": "Libra"},
    )
    assert compatibility.status_code == 200

    ticket = client.post(
        "/api/v1/support/tickets",
        headers=free_headers,
        json={"subject": "Ajuda no aplicativo", "message": "Preciso de ajuda com minha consulta."},
    )
    assert ticket.status_code == 201, ticket.text
    answered = client.patch(
        f"/api/v1/support/admin/tickets/{ticket.json()['id']}",
        headers=admin_headers,
        json={"admin_response": "Seu chamado foi analisado e resolvido."},
    )
    assert answered.status_code == 200, answered.text

    broadcast = client.post(
        "/api/v1/admin/notifications/broadcast",
        headers=admin_headers,
        json={"title": "Nova live", "message": "A live começará em breve.", "vip_only": True},
    )
    assert broadcast.status_code == 200
    notifications = client.get("/api/v1/notifications", headers=free_headers)
    assert notifications.status_code == 200
    assert len(notifications.json()) >= 3
    assert client.post("/api/v1/notifications/read-all", headers=free_headers).status_code == 200

    # Admin controls a user and protects its own account from self-blocking.
    updated = client.patch(
        f"/api/v1/admin/users/{second_user['id']}",
        headers=admin_headers,
        json={"is_blocked": True},
    )
    assert updated.status_code == 200
    assert updated.json()["is_blocked"] is True
    admin_user = admin_login.json()["user"]
    assert client.patch(
        f"/api/v1/admin/users/{admin_user['id']}",
        headers=admin_headers,
        json={"is_blocked": True},
    ).status_code == 400
