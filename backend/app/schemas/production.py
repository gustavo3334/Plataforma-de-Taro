from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DeviceTokenCreate(BaseModel):
    provider: Literal["web", "android", "ios"] = "web"
    token: str = Field(min_length=20, max_length=1000)
    device_name: str | None = Field(default=None, max_length=160)
    platform: str | None = Field(default=None, max_length=80)


class DeviceTokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    provider: str
    device_name: str | None
    platform: str | None
    is_active: bool
    created_at: datetime
    last_seen_at: datetime


class ConsentCreate(BaseModel):
    consent_type: Literal["terms", "privacy", "marketing", "whatsapp", "push"]
    version: str = Field(min_length=1, max_length=40)
    granted: bool


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    consent_type: str
    version: str
    granted: bool
    created_at: datetime


class DataRequestCreate(BaseModel):
    request_type: Literal["export", "delete", "rectify"]
    reason: str | None = Field(default=None, max_length=1000)


class DataRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    request_type: str
    status: str
    reason: str | None
    result_url: str | None
    scheduled_for: datetime | None
    completed_at: datetime | None
    created_at: datetime


class FileAssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    original_name: str
    storage_key: str
    public_url: str
    content_type: str
    size_bytes: int
    checksum_sha256: str
    purpose: str
    is_public: bool
    created_at: datetime


class BroadcastCreate(BaseModel):
    name: str = Field(min_length=3, max_length=180)
    channel: Literal["in_app", "email", "push", "whatsapp"]
    title: str | None = Field(default=None, max_length=180)
    message: str = Field(min_length=1, max_length=4000)
    audience: Literal["all", "free", "vip"] = "all"
    scheduled_at: datetime | None = None


class BroadcastOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    channel: str
    title: str | None
    message: str
    audience: str
    status: str
    scheduled_at: datetime | None
    total_recipients: int
    sent_count: int
    failed_count: int
    created_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor_user_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    request_id: str | None
    ip_address: str | None
    metadata_json: dict
    created_at: datetime


class EmailTokenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=500)
