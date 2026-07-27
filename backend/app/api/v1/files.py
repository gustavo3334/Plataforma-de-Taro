from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.entities import FileAsset, User, utcnow
from app.schemas.production import FileAssetOut
from app.services.storage import (
    create_presigned_upload,
    delete_object,
    resolve_storage_url,
    store_upload,
    verify_direct_upload,
)

router = APIRouter(prefix="/files", tags=["Arquivos"])


class PresignUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=3, max_length=160)
    size_bytes: int = Field(gt=0)
    purpose: str = Field(default="general", max_length=80)
    is_public: bool = False


class CompleteUploadRequest(BaseModel):
    key: str = Field(min_length=3, max_length=600)
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=3, max_length=160)
    size_bytes: int = Field(gt=0)
    checksum_sha256: str | None = Field(default=None, min_length=64, max_length=64, pattern=r"^[0-9a-fA-F]{64}$")
    purpose: str = Field(default="general", max_length=80)
    is_public: bool = False


def _clean_purpose(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-")[:80] or "general"


def _asset_payload(asset: FileAsset, public_url: str) -> dict:
    return {
        "id": asset.id,
        "original_name": asset.original_name,
        "storage_key": asset.storage_key,
        "public_url": public_url,
        "content_type": asset.content_type,
        "size_bytes": asset.size_bytes,
        "checksum_sha256": asset.checksum_sha256,
        "purpose": asset.purpose,
        "is_public": asset.is_public,
        "created_at": asset.created_at,
    }


@router.post("/presign")
async def presign_upload(payload: PresignUploadRequest, _: User = Depends(get_current_user)):
    purpose = _clean_purpose(payload.purpose)
    return await create_presigned_upload(
        filename=payload.filename,
        content_type=payload.content_type,
        size_bytes=payload.size_bytes,
        folder=purpose,
        is_public=payload.is_public,
    )


@router.post("/complete", response_model=FileAssetOut, status_code=201)
async def complete_upload(payload: CompleteUploadRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    purpose = _clean_purpose(payload.purpose)
    if not payload.key.startswith(f"{purpose}/"):
        raise HTTPException(status_code=400, detail="Chave de armazenamento inválida para a finalidade informada")
    if Path(payload.filename).suffix.lower() != Path(payload.key).suffix.lower():
        raise HTTPException(status_code=400, detail="Extensão do arquivo não confere")
    verified = await verify_direct_upload(key=payload.key, expected_size=payload.size_bytes, expected_content_type=payload.content_type)
    existing = await db.scalar(select(FileAsset).where(FileAsset.storage_key == payload.key))
    if existing:
        if existing.owner_user_id != current_user.id:
            raise HTTPException(status_code=409, detail="Arquivo já registrado por outro usuário")
        return _asset_payload(existing, await resolve_storage_url(existing.public_url))

    storage_reference = (
        f"{settings.storage_public_base_url.rstrip('/')}/{payload.key}"
        if payload.is_public and settings.storage_public_base_url
        else f"s3://{payload.key}"
    )
    asset = FileAsset(
        owner_user_id=current_user.id,
        original_name=payload.filename,
        storage_key=payload.key,
        public_url=storage_reference,
        content_type=payload.content_type,
        size_bytes=payload.size_bytes,
        checksum_sha256=(payload.checksum_sha256.lower() if payload.checksum_sha256 else hashlib.sha256(
            f"{payload.key}:{payload.size_bytes}:{verified.get('etag', '')}".encode()
        ).hexdigest()),
        purpose=purpose,
        is_public=payload.is_public,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return _asset_payload(asset, await resolve_storage_url(asset.public_url))


@router.post("/upload", response_model=FileAssetOut, status_code=201)
async def upload_file(
    purpose: str = Form(default="general"),
    is_public: bool = Form(default=False),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Kept for local development/small files. Browser uploads in production use /presign + /complete.
    stored = await store_upload(file, folder=_clean_purpose(purpose), is_public=is_public)
    asset = FileAsset(
        owner_user_id=current_user.id,
        original_name=stored.original_name,
        storage_key=stored.key,
        public_url=stored.url,
        content_type=stored.content_type,
        size_bytes=stored.size_bytes,
        checksum_sha256=stored.checksum_sha256,
        purpose=_clean_purpose(purpose),
        is_public=is_public,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return _asset_payload(asset, await resolve_storage_url(asset.public_url))


@router.get("/me", response_model=list[FileAssetOut])
async def my_files(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = list(await db.scalars(
        select(FileAsset)
        .where(FileAsset.owner_user_id == current_user.id, FileAsset.is_deleted.is_(False))
        .order_by(FileAsset.created_at.desc())
    ))
    return [_asset_payload(item, await resolve_storage_url(item.public_url)) for item in rows]


@router.delete("/{asset_id}", status_code=204)
async def remove_file(asset_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    asset = await db.get(FileAsset, asset_id)
    if not asset or asset.is_deleted:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado")
    if asset.owner_user_id != current_user.id and current_user.role.value != "admin":
        raise HTTPException(status_code=403, detail="Sem permissão para excluir este arquivo")
    await delete_object(asset.storage_key)
    asset.is_deleted = True
    asset.deleted_at = utcnow()
    await db.commit()
