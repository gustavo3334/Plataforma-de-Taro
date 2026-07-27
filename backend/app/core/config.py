from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Oráculos Keli Kali API"
    app_version: str = "2.1.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    timezone: str = "America/Sao_Paulo"

    # Vercel automatically exposes these. They are optional locally.
    vercel: str | None = None
    vercel_env: str | None = None
    vercel_url: str | None = None
    vercel_project_production_url: str | None = None

    database_url: str = f"sqlite+aiosqlite:///{BASE_DIR / 'oraculos.db'}"
    database_pool_size: int = 3
    database_max_overflow: int = 2
    auto_create_tables: bool = True
    auto_seed: bool = True

    redis_url: str | None = None
    cache_ttl_seconds: int = 300
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 12

    secret_key: str = "CHANGE-ME-IN-PRODUCTION-USE-A-LONG-RANDOM-SECRET"
    access_token_minutes: int = 30
    refresh_token_days: int = 30
    password_reset_minutes: int = 30
    email_verification_minutes: int = 1440
    max_login_attempts: int = 8
    login_lock_minutes: int = 15

    # NoDecode avoids pydantic-settings attempting JSON parsing before our validator.
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
    ]
    trusted_hosts: Annotated[list[str], NoDecode] = ["localhost", "127.0.0.1", "testserver"]

    upload_dir: Path = BASE_DIR / "uploads"
    max_upload_mb: int = 250
    public_base_url: str = "http://localhost:8000"
    frontend_public_url: str = "http://localhost:8000/app/"
    frontend_dir: Path = BASE_DIR.parent / "frontend"

    storage_provider: Literal["local", "s3"] = "local"
    s3_endpoint_url: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_bucket: str | None = None
    s3_region: str = "auto"
    storage_public_base_url: str | None = None
    signed_download_seconds: int = 900
    signed_upload_seconds: int = 900

    email_provider: Literal["console", "smtp"] = "console"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str = "Oráculos Keli Kali"
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    push_provider: Literal["local", "firebase"] = "local"
    firebase_credentials_json: str | None = None

    whatsapp_provider: Literal["local", "meta"] = "local"
    whatsapp_phone_number_id: str | None = None
    whatsapp_access_token: str | None = None
    whatsapp_verify_token: str | None = None
    whatsapp_api_version: str = "v22.0"

    default_admin_email: str = "admin@kelikali.com"
    default_admin_password: str = "admin123"
    default_admin_name: str = "Keli Kali Admin"

    ai_provider: Literal["local", "openai"] = "local"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5-mini"

    google_client_id: str | None = None
    apple_client_id: str | None = None

    payment_provider: Literal["dev", "mercadopago"] = "dev"
    mercado_pago_access_token: str | None = None
    mercado_pago_webhook_secret: str | None = None
    mercado_pago_webhook_tolerance_seconds: int = 300

    live_provider: Literal["dev", "livekit"] = "dev"
    livekit_url: str = "ws://localhost:7880"
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "secret"

    # Vercel Cron sends Authorization: Bearer <CRON_SECRET> automatically.
    cron_secret: str | None = None

    metrics_enabled: bool = True
    sentry_dsn: str | None = None
    log_level: str = "INFO"

    lgpd_data_retention_days: int = 365
    account_deletion_grace_days: int = 7

    @field_validator("cors_origins", "trusted_hosts", mode="before")
    @classmethod
    def parse_list(cls, value):
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                try:
                    decoded = json.loads(raw)
                    if isinstance(decoded, list):
                        return [str(item).strip() for item in decoded if str(item).strip()]
                except json.JSONDecodeError:
                    pass
            return [item.strip() for item in raw.split(",") if item.strip()]
        return value

    @field_validator("upload_dir", "frontend_dir", mode="before")
    @classmethod
    def parse_paths(cls, value):
        return Path(value)

    @model_validator(mode="after")
    def resolve_vercel_urls(self):
        # Keep a single origin in production whenever the user did not override it.
        host = self.vercel_project_production_url or self.vercel_url
        if host:
            origin = host if host.startswith("http") else f"https://{host}"
            if self.public_base_url.startswith("http://localhost"):
                self.public_base_url = origin.rstrip("/")
            if self.frontend_public_url.startswith("http://localhost"):
                self.frontend_public_url = f"{origin.rstrip('/')}/app/"

        # Vercel Functions expose a read-only application filesystem. The only
        # writable scratch area is /tmp. Until a managed PostgreSQL DATABASE_URL
        # is configured, use an ephemeral SQLite database there so the first
        # deployment can boot and the frontend/API can be exercised.
        # This is intentionally a bootstrap/development fallback; production data
        # must use PostgreSQL because /tmp is not persistent across instances.
        if self.is_vercel and self.database_url.startswith("sqlite"):
            self.database_url = "sqlite+aiosqlite:////tmp/oraculos.db"

        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_vercel(self) -> bool:
        return bool(self.vercel or self.vercel_env or self.vercel_url)


@lru_cache
def get_settings() -> Settings:
    loaded = Settings()
    # Vercel Functions have an ephemeral/read-only application filesystem.
    # Only create local upload folders when local storage is actually in use.
    if loaded.storage_provider == "local" and not loaded.is_vercel:
        loaded.upload_dir.mkdir(parents=True, exist_ok=True)
    return loaded


settings = get_settings()
