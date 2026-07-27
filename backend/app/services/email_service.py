from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

import anyio

from app.core.config import settings

logger = logging.getLogger("keli.email")


def _send_message(message: EmailMessage) -> None:
    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("Servidor SMTP não configurado")
    smtp_cls = smtplib.SMTP_SSL if settings.smtp_use_ssl else smtplib.SMTP
    with smtp_cls(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        if not settings.smtp_use_ssl and settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password or "")
        smtp.send_message(message)


async def send_email(to: str, subject: str, text: str, html: str | None = None) -> bool:
    if settings.email_provider == "console" or not settings.smtp_host or not settings.smtp_from_email:
        logger.info("EMAIL DEV | to=%s | subject=%s | body=%s", to, subject, text)
        return True
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    message["To"] = to
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")
    try:
        await anyio.to_thread.run_sync(_send_message, message)
        return True
    except Exception:
        logger.exception("Falha ao enviar e-mail para %s", to)
        if settings.is_production:
            raise
        return False


async def send_password_reset(email: str, token: str) -> bool:
    reset_url = f"{settings.frontend_public_url}?reset_token={quote(token)}"
    text = (
        "Recebemos uma solicitação para alterar sua senha.\n\n"
        f"Abra este endereço para continuar:\n{reset_url}\n\n"
        f"O link expira em {settings.password_reset_minutes} minutos. "
        "Ignore esta mensagem caso não tenha solicitado a alteração."
    )
    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:560px;margin:auto">
      <h2>Recuperação de senha</h2>
      <p>Recebemos uma solicitação para alterar sua senha.</p>
      <p><a href="{reset_url}" style="display:inline-block;padding:12px 18px;background:#6d28d9;color:#fff;text-decoration:none;border-radius:8px">Alterar senha</a></p>
      <p>O link expira em {settings.password_reset_minutes} minutos.</p>
    </div>
    """
    return await send_email(email, "Recuperação de senha — Oráculos Keli Kali", text, html)


async def send_email_verification(email: str, token: str) -> bool:
    verify_url = f"{settings.frontend_public_url}?verify_email_token={quote(token)}"
    text = f"Confirme seu e-mail acessando: {verify_url}"
    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:560px;margin:auto">
      <h2>Confirme seu e-mail</h2>
      <p>Finalize seu cadastro no Oráculos com Keli Kali.</p>
      <p><a href="{verify_url}" style="display:inline-block;padding:12px 18px;background:#6d28d9;color:#fff;text-decoration:none;border-radius:8px">Confirmar e-mail</a></p>
    </div>
    """
    return await send_email(email, "Confirme seu e-mail — Oráculos Keli Kali", text, html)


async def send_order_update(email: str, order_id: str, status_label: str) -> bool:
    return await send_email(
        email,
        "Atualização do seu atendimento — Oráculos Keli Kali",
        f"Seu pedido {order_id} foi atualizado para: {status_label}.",
    )
