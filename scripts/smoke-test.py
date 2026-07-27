from __future__ import annotations

import sys
import time
import uuid

import httpx

BASE = "http://127.0.0.1:8000/api/v1"


def check(response: httpx.Response, expected=(200, 201, 204)):
    if response.status_code not in expected:
        raise RuntimeError(f"{response.request.method} {response.request.url}: {response.status_code} {response.text}")
    return response.json() if response.content else None


def main() -> int:
    with httpx.Client(timeout=30) as client:
        readiness = check(client.get(f"{BASE}/system/readiness"))
        print("✓ Backend pronto:", readiness["environment"])

        email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
        data = check(client.post(f"{BASE}/auth/register", json={
            "name": "Teste Integrado", "email": email, "phone": None,
            "password": "SenhaForte123!", "accepted_terms": True, "is_over_18": True,
        }))
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        print("✓ Cadastro, JWT e consentimento inicial")

        check(client.post(f"{BASE}/daily/energy", headers=headers))
        check(client.post(f"{BASE}/daily/question", headers=headers, json={"question": "Como está minha energia hoje?"}))
        print("✓ Jornada diária")

        services = check(client.get(f"{BASE}/services", headers=headers))
        assert len(services) >= 10
        order = check(client.post(f"{BASE}/orders", headers=headers, json={
            "service_id": services[0]["id"], "question": "Pergunta do smoke test",
        }))
        idem = str(uuid.uuid4())
        payment_headers = {**headers, "Idempotency-Key": idem}
        checkout_payload = {"order_id": order["id"], "method": "pix"}
        first = check(client.post(f"{BASE}/payments/checkout", headers=payment_headers, json=checkout_payload))
        second = check(client.post(f"{BASE}/payments/checkout", headers=payment_headers, json=checkout_payload))
        assert first["id"] == second["id"]
        check(client.post(f"{BASE}/payments/dev/{first['id']}/approve", headers=headers))
        print("✓ Pedido, checkout idempotente e pagamento local")

        check(client.post(f"{BASE}/privacy/consents", headers=headers, json={
            "consent_type": "marketing", "version": "1.0", "granted": True,
        }))
        check(client.post(f"{BASE}/privacy/requests", headers=headers, json={
            "request_type": "export", "reason": "Smoke test",
        }))
        check(client.post(f"{BASE}/devices", headers=headers, json={
            "provider": "web", "token": "smoke-device-" + uuid.uuid4().hex * 2,
            "device_name": "Smoke Browser", "platform": "web",
        }))
        print("✓ LGPD, exportação e dispositivo push")

        admin = check(client.post(f"{BASE}/auth/login", json={"identifier": "admin@kelikali.com", "password": "admin123"}))
        admin_headers = {"Authorization": f"Bearer {admin['access_token']}"}
        check(client.get(f"{BASE}/admin/dashboard", headers=admin_headers))
        campaign = check(client.post(f"{BASE}/admin/broadcasts", headers=admin_headers, json={
            "name": "Smoke Broadcast", "channel": "in_app", "title": "Teste",
            "message": "Mensagem processada pelo worker.", "audience": "all",
        }))
        check(client.post(f"{BASE}/admin/broadcasts/{campaign['id']}/send", headers=admin_headers))
        for _ in range(15):
            notifications = check(client.get(f"{BASE}/notifications", headers=headers))
            if any(item["message"] == "Mensagem processada pelo worker." for item in notifications):
                break
            time.sleep(1)
        else:
            raise RuntimeError("Worker não entregou a campanha dentro do prazo")
        print("✓ Worker, outbox e campanha interna")

        live = check(client.post(f"{BASE}/live/admin", headers=admin_headers, json={"title": "Smoke Live", "description": "Teste", "vip_only": False}))
        check(client.post(f"{BASE}/live/admin/{live['id']}/start", headers=admin_headers))
        join = check(client.post(f"{BASE}/live/{live['id']}/join", headers=headers))
        assert join["can_publish_camera"] is False
        check(client.post(f"{BASE}/live/admin/{live['id']}/end", headers=admin_headers))
        print("✓ Live e permissões")

        check(client.get(f"{BASE}/admin/audit", headers=admin_headers))
        print("✓ Auditoria administrativa")
        print("\nTodos os testes principais passaram.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("FALHA:", exc, file=sys.stderr)
        raise SystemExit(1)
