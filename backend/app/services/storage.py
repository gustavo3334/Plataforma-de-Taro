from __future__ import annotations

import hashlib
import mimetypes
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

import anyio
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings


ALLOWED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif",
    ".mp4", ".mov", ".webm",
    ".mp3", ".wav", ".m4a",
    ".pdf", ".json",
}
ALLOWED_MIME_PREFIXES = ("image/", "video/", "audio/")
ALLOWED_EXACT_MIMES = {"application/pdf", "application/json"}


@dataclass(slots=True)
class StoredObject:
    key: str
    url: str
    content_type: str
    size_bytes: int
    checksum_sha256: str
    original_name: str


def safe_filename(filename: str) -> str:
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "-", Path(filename).stem).strip("-") or "arquivo"
    suffix = Path(filename).suffix.lower()
    return f"{stem}-{uuid.uuid4().hex[:16]}{suffix}"


def validate_upload_metadata(filename: str, content_type: str, size_bytes: int | None = None) -> None:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Extensão de arquivo não permitida")
    if not (content_type.startswith(ALLOWED_MIME_PREFIXES) or content_type in ALLOWED_EXACT_MIMES):
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Tipo MIME não permitido")
    if size_bytes is not None:
        if size_bytes <= 0:
            raise HTTPException(status_code=400, detail="Arquivo vazio")
        if size_bytes > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"Arquivo acima de {settings.max_upload_mb} MB")


def _s3_client():
    try:
        import boto3
    except ImportError as exc:
        raise RuntimeError("Instale boto3 para utilizar S3/Cloudflare R2") from exc
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        region_name=settings.s3_region,
    )


def _storage_reference(key: str, *, is_public: bool = False) -> str:
    base = (settings.storage_public_base_url or "").rstrip("/")
    if is_public and base:
        return f"{base}/{key}"
    return f"s3://{key}"


def _presigned_get(key: str) -> str:
    return _s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": key},
        ExpiresIn=settings.signed_download_seconds,
    )


def _presigned_put(key: str, content_type: str) -> str:
    return _s3_client().generate_presigned_url(
        "put_object",
        Params={"Bucket": settings.s3_bucket, "Key": key, "ContentType": content_type},
        ExpiresIn=settings.signed_upload_seconds,
    )


def _head_s3(key: str) -> dict:
    return _s3_client().head_object(Bucket=settings.s3_bucket, Key=key)


def _upload_s3(key: str, content: bytes, content_type: str, *, is_public: bool = False) -> str:
    client = _s3_client()
    client.put_object(
        Bucket=settings.s3_bucket,
        Key=key,
        Body=content,
        ContentType=content_type,
        CacheControl="private, max-age=0" if not is_public else "public, max-age=31536000, immutable",
        Metadata={"sha256": hashlib.sha256(content).hexdigest()},
    )
    return _storage_reference(key, is_public=is_public)


def _delete_s3(key: str) -> None:
    _s3_client().delete_object(Bucket=settings.s3_bucket, Key=key)


async def create_presigned_upload(*, filename: str, content_type: str, size_bytes: int, folder: str, is_public: bool = False) -> dict:
    if settings.storage_provider != "s3":
        raise HTTPException(status_code=409, detail="Upload direto está disponível somente com S3/R2")
    if not all([settings.s3_access_key_id, settings.s3_secret_access_key, settings.s3_bucket]):
        raise HTTPException(status_code=503, detail="Armazenamento S3/R2 não configurado")
    validate_upload_metadata(filename, content_type, size_bytes)
    clean_folder = re.sub(r"[^a-zA-Z0-9/_-]+", "-", folder).strip("/") or "general"
    key = f"{clean_folder}/{safe_filename(filename)}"
    upload_url = await anyio.to_thread.run_sync(_presigned_put, key, content_type)
    return {
        "key": key,
        "upload_url": upload_url,
        "headers": {"Content-Type": content_type},
        "storage_reference": _storage_reference(key, is_public=is_public),
        "expires_in": settings.signed_upload_seconds,
    }


async def verify_direct_upload(*, key: str, expected_size: int, expected_content_type: str) -> dict:
    if settings.storage_provider != "s3":
        raise HTTPException(status_code=409, detail="Confirmação direta está disponível somente com S3/R2")
    try:
        head = await anyio.to_thread.run_sync(_head_s3, key)
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Arquivo enviado não foi encontrado no armazenamento") from exc
    actual_size = int(head.get("ContentLength") or 0)
    actual_type = str(head.get("ContentType") or "application/octet-stream")
    if actual_size != expected_size:
        raise HTTPException(status_code=409, detail="Tamanho do arquivo no armazenamento não confere")
    if expected_content_type and actual_type != expected_content_type:
        raise HTTPException(status_code=409, detail="Tipo do arquivo no armazenamento não confere")
    return {
        "size_bytes": actual_size,
        "content_type": actual_type,
        "etag": str(head.get("ETag") or "").strip('"'),
    }


async def resolve_storage_url(value: str | None) -> str:
    if not value:
        return ""
    if value.startswith("s3://"):
        key = value[5:]
        if not settings.s3_bucket:
            return ""
        return await anyio.to_thread.run_sync(_presigned_get, key)
    return value


async def store_upload(file: UploadFile, *, folder: str = "general", is_public: bool = False) -> StoredObject:
    original_name = file.filename or "arquivo"
    content_type = file.content_type or mimetypes.guess_type(original_name)[0] or "application/octet-stream"
    content = await file.read()
    validate_upload_metadata(original_name, content_type, len(content))

    filename = safe_filename(original_name)
    clean_folder = re.sub(r"[^a-zA-Z0-9/_-]+", "-", folder).strip("/") or "general"
    key = f"{clean_folder}/{filename}"
    checksum = hashlib.sha256(content).hexdigest()

    if settings.storage_provider == "s3":
        if not all([settings.s3_access_key_id, settings.s3_secret_access_key, settings.s3_bucket]):
            raise HTTPException(status_code=503, detail="Armazenamento S3/R2 não configurado")
        url = await anyio.to_thread.run_sync(lambda: _upload_s3(key, content, content_type, is_public=is_public))
    else:
        destination = settings.upload_dir / key
        destination.parent.mkdir(parents=True, exist_ok=True)
        await anyio.to_thread.run_sync(destination.write_bytes, content)
        url = f"{settings.public_base_url.rstrip('/')}/uploads/{key}"

    return StoredObject(key=key, url=url, content_type=content_type, size_bytes=len(content), checksum_sha256=checksum, original_name=original_name)


async def store_bytes(*, filename: str, content: bytes, content_type: str, folder: str = "general", is_public: bool = False) -> StoredObject:
    validate_upload_metadata(filename, content_type, len(content))
    safe = safe_filename(filename)
    clean_folder = re.sub(r"[^a-zA-Z0-9/_-]+", "-", folder).strip("/") or "general"
    key = f"{clean_folder}/{safe}"
    checksum = hashlib.sha256(content).hexdigest()
    if settings.storage_provider == "s3":
        if not all([settings.s3_access_key_id, settings.s3_secret_access_key, settings.s3_bucket]):
            raise RuntimeError("Armazenamento S3/R2 não configurado")
        url = await anyio.to_thread.run_sync(lambda: _upload_s3(key, content, content_type, is_public=is_public))
    else:
        destination = settings.upload_dir / key
        destination.parent.mkdir(parents=True, exist_ok=True)
        await anyio.to_thread.run_sync(destination.write_bytes, content)
        url = f"{settings.public_base_url.rstrip('/')}/uploads/{key}"
    return StoredObject(key=key, url=url, content_type=content_type, size_bytes=len(content), checksum_sha256=checksum, original_name=filename)


async def save_upload(file: UploadFile) -> str:
    stored = await store_upload(file, folder="content", is_public=False)
    return stored.url


async def delete_object(key: str) -> None:
    if settings.storage_provider == "s3":
        await anyio.to_thread.run_sync(_delete_s3, key)
        return
    path = settings.upload_dir / key
    if path.exists() and path.is_file():
        await anyio.to_thread.run_sync(path.unlink)
