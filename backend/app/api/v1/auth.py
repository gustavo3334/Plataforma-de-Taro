from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import anyio

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    hash_token_identifier,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import (ConsentRecord, EmailVerificationToken, LoginAttempt, PasswordResetToken, RefreshToken, SocialAccount, User, Wallet, utcnow)
from app.services.email_service import send_email_verification, send_password_reset
from app.schemas.production import EmailTokenRequest
from app.schemas.api import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    ResetPasswordRequest,
    SocialLoginRequest,
    TokenResponse,
    UserCreate,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Autenticação"])


def _expired(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value <= datetime.now(timezone.utc)


def _identifier_hash(identifier: str) -> str:
    return hashlib.sha256(identifier.strip().lower().encode("utf-8")).hexdigest()


async def _login_is_locked(db: AsyncSession, identifier: str, ip_address: str | None) -> bool:
    since = utcnow() - timedelta(minutes=settings.login_lock_minutes)
    query = select(func.count(LoginAttempt.id)).where(
        LoginAttempt.identifier_hash == _identifier_hash(identifier),
        LoginAttempt.succeeded.is_(False),
        LoginAttempt.created_at >= since,
    )
    if ip_address:
        query = query.where(LoginAttempt.ip_address == ip_address)
    failures = int(await db.scalar(query) or 0)
    return failures >= settings.max_login_attempts


async def _record_login(db: AsyncSession, identifier: str, ip_address: str | None, succeeded: bool) -> None:
    db.add(LoginAttempt(identifier_hash=_identifier_hash(identifier), ip_address=ip_address, succeeded=succeeded))
    await db.flush()


async def _issue_tokens(db: AsyncSession, user: User) -> TokenResponse:
    access = create_access_token(user.id, user.role.value, user.plan.value)
    refresh, jti, expires_at = create_refresh_token(user.id)
    db.add(RefreshToken(user_id=user.id, jti_hash=hash_token_identifier(jti), expires_at=expires_at))
    await db.commit()
    await db.refresh(user)
    return TokenResponse(access_token=access, refresh_token=refresh, user=UserOut.model_validate(user))


async def _verify_social_token(provider: str, token: str) -> dict:
    if provider == "google":
        if not settings.google_client_id:
            raise HTTPException(status_code=503, detail="GOOGLE_CLIENT_ID não configurado")
        try:
            from google.auth.transport import requests as google_requests
            from google.oauth2 import id_token as google_id_token
            return await anyio.to_thread.run_sync(
                lambda: google_id_token.verify_oauth2_token(token, google_requests.Request(), settings.google_client_id)
            )
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Token Google inválido") from exc
    if not settings.apple_client_id:
        raise HTTPException(status_code=503, detail="APPLE_CLIENT_ID não configurado")
    try:
        from jwt import PyJWKClient
        jwk_client = PyJWKClient("https://appleid.apple.com/auth/keys")
        signing_key = await anyio.to_thread.run_sync(lambda: jwk_client.get_signing_key_from_jwt(token))
        return decode_apple_token(token, signing_key.key)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Token Apple inválido") from exc


def decode_apple_token(token: str, key) -> dict:
    import jwt as pyjwt
    return pyjwt.decode(
        token,
        key,
        algorithms=["RS256"],
        audience=settings.apple_client_id,
        issuer="https://appleid.apple.com",
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, request: Request, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower()
    exists = await db.scalar(select(User).where(or_(User.email == email, User.phone == payload.phone if payload.phone else False)))
    if exists:
        raise HTTPException(status_code=409, detail="E-mail ou telefone já cadastrado")
    user = User(
        name=payload.name.strip(),
        email=email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        birth_date=payload.birth_date,
        birth_time=payload.birth_time,
        birth_city=payload.birth_city,
        main_interest=payload.main_interest,
        is_active=True,
        is_over_18=True,
        accepted_terms_at=utcnow(),
        is_verified=settings.environment in {"development", "test"},
    )
    db.add(user)
    await db.flush()
    db.add(Wallet(user_id=user.id, balance=0))
    db.add(ConsentRecord(
        user_id=user.id, consent_type="terms", version="1.0", granted=True,
        ip_address=request.client.host if request.client else None, user_agent=request.headers.get("user-agent"),
    ))
    token = generate_reset_token()
    db.add(EmailVerificationToken(
        user_id=user.id, token_hash=hash_reset_token(token),
        expires_at=utcnow() + timedelta(minutes=settings.email_verification_minutes),
    ))
    await db.commit()
    await db.refresh(user)
    await send_email_verification(user.email, token)
    return await _issue_tokens(db, user)


@router.post("/social", response_model=TokenResponse)
async def social_login(payload: SocialLoginRequest, db: AsyncSession = Depends(get_db)):
    claims = await _verify_social_token(payload.provider, payload.id_token)
    provider_user_id = str(claims.get("sub") or "")
    if not provider_user_id:
        raise HTTPException(status_code=400, detail="O provedor não retornou um identificador")
    social = await db.scalar(select(SocialAccount).where(
        SocialAccount.provider == payload.provider,
        SocialAccount.provider_user_id == provider_user_id,
    ))
    user = await db.get(User, social.user_id) if social else None
    email = str(claims.get("email") or "").lower()
    if not user:
        if not email:
            raise HTTPException(status_code=400, detail="O provedor não retornou e-mail no primeiro acesso")
        user = await db.scalar(select(User).where(User.email == email))
        if not user:
            display_name = payload.name or claims.get("name") or email.split("@", 1)[0]
            user = User(
                name=str(display_name)[:160],
                email=email,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                is_active=True,
                is_verified=bool(claims.get("email_verified", True)),
            )
            db.add(user)
            await db.flush()
            db.add(Wallet(user_id=user.id, balance=0))
        db.add(SocialAccount(user_id=user.id, provider=payload.provider, provider_user_id=provider_user_id))
        await db.commit()
        await db.refresh(user)
    if user.is_blocked or not user.is_active:
        raise HTTPException(status_code=403, detail="Conta inativa ou bloqueada")
    user.last_login_at = utcnow()
    await db.commit()
    return await _issue_tokens(db, user)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    identifier = payload.login_identifier
    ip_address = request.client.host if request.client else None
    if await _login_is_locked(db, identifier, ip_address):
        raise HTTPException(status_code=429, detail=f"Muitas tentativas. Aguarde {settings.login_lock_minutes} minutos.")
    if "@" in identifier:
        condition = User.email == identifier.lower()
    else:
        condition = User.phone == identifier
    user = await db.scalar(select(User).where(condition))
    valid = bool(user and verify_password(payload.password, user.password_hash))
    await _record_login(db, identifier, ip_address, valid)
    if not valid:
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail/telefone ou senha inválidos")
    if not user.is_active or user.is_blocked:
        await db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Conta inativa ou bloqueada")
    user.last_login_at = utcnow()
    await db.commit()
    return await _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        data = decode_token(payload.refresh_token, expected_type="refresh")
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    stored = await db.scalar(select(RefreshToken).where(RefreshToken.jti_hash == hash_token_identifier(data["jti"])))
    if not stored or stored.revoked_at or _expired(stored.expires_at):
        raise HTTPException(status_code=401, detail="Refresh token revogado ou expirado")
    user = await db.get(User, data["sub"])
    if not user or not user.is_active or user.is_blocked:
        raise HTTPException(status_code=401, detail="Usuário inválido")
    stored.revoked_at = utcnow()
    await db.commit()
    return await _issue_tokens(db, user)


@router.post("/logout", response_model=MessageResponse)
async def logout(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        data = decode_token(payload.refresh_token, expected_type="refresh")
        stored = await db.scalar(select(RefreshToken).where(RefreshToken.jti_hash == hash_token_identifier(data["jti"])))
        if stored and not stored.revoked_at:
            stored.revoked_at = utcnow()
            await db.commit()
    except ValueError:
        pass
    return MessageResponse(message="Sessão encerrada")


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == payload.email.lower()))
    response: dict[str, str] = {"message": "Se a conta existir, as instruções serão enviadas."}
    if user:
        token = generate_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(token),
                expires_at=utcnow() + timedelta(minutes=settings.password_reset_minutes),
            )
        )
        await db.commit()
        sent = await send_password_reset(user.email, token)
        if settings.environment in {"development", "test"}:
            response["development_reset_token"] = token
            response["email_sent"] = str(sent).lower()
    return response


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    stored = await db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(payload.token)))
    if not stored or stored.used_at or _expired(stored.expires_at):
        raise HTTPException(status_code=400, detail="Token inválido ou expirado")
    user = await db.get(User, stored.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    user.password_hash = hash_password(payload.new_password)
    stored.used_at = utcnow()
    active_tokens = await db.scalars(select(RefreshToken).where(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None),
    ))
    for token_row in active_tokens:
        token_row.revoked_at = utcnow()
    await db.commit()
    return MessageResponse(message="Senha alterada com sucesso. As outras sessões foram encerradas.")


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(payload: EmailTokenRequest, db: AsyncSession = Depends(get_db)):
    stored = await db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.token_hash == hash_reset_token(payload.token)))
    if not stored or stored.used_at or _expired(stored.expires_at):
        raise HTTPException(status_code=400, detail="Token de confirmação inválido ou expirado")
    user = await db.get(User, stored.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    user.is_verified = True
    stored.used_at = utcnow()
    await db.commit()
    return MessageResponse(message="E-mail confirmado com sucesso")


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if current_user.is_verified:
        return MessageResponse(message="E-mail já confirmado")
    token = generate_reset_token()
    db.add(EmailVerificationToken(
        user_id=current_user.id, token_hash=hash_reset_token(token),
        expires_at=utcnow() + timedelta(minutes=settings.email_verification_minutes),
    ))
    await db.commit()
    await send_email_verification(current_user.email, token)
    return MessageResponse(message="Novo e-mail de confirmação enviado")
