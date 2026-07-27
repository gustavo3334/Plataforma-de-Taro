from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_optional_user, require_admin
from app.db.session import get_db
from app.models.entities import AccessLevel, Content, ContentPurchase, ContentStatus, User, UserPlan
from app.schemas.api import ContentCreate, ContentOut, ContentUpdate, MessageResponse
from app.services.storage import resolve_storage_url, save_upload

router = APIRouter(prefix="/contents", tags=["Conteúdos"])


async def _has_access(db: AsyncSession, content: Content, user: User | None) -> bool:
    if content.access_level == AccessLevel.FREE:
        return True
    if not user:
        return False
    if user.role.value == "admin" or (content.access_level == AccessLevel.VIP and user.plan == UserPlan.VIP):
        return True
    if content.access_level == AccessLevel.PAID:
        purchase = await db.scalar(select(ContentPurchase).where(ContentPurchase.user_id == user.id, ContentPurchase.content_id == content.id))
        return purchase is not None
    return False


@router.get("", response_model=list[ContentOut])
async def list_contents(
    category: str | None = None,
    content_type: str | None = None,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Content).where(Content.status == ContentStatus.PUBLISHED).order_by(Content.is_featured.desc(), Content.published_at.desc())
    if category:
        query = query.where(Content.category == category)
    if content_type:
        query = query.where(Content.content_type == content_type)
    items = list((await db.scalars(query)).all())
    output: list[ContentOut] = []
    for item in items:
        data = ContentOut.model_validate(item)
        data.has_access = await _has_access(db, item, current_user)
        if not data.has_access:
            data.file_url = ""
        else:
            data.file_url = await resolve_storage_url(item.file_url)
        output.append(data)
    return output


@router.get("/{content_id}", response_model=ContentOut)
async def get_content(content_id: str, current_user: User | None = Depends(get_optional_user), db: AsyncSession = Depends(get_db)):
    item = await db.get(Content, content_id)
    if not item or item.status != ContentStatus.PUBLISHED:
        raise HTTPException(status_code=404, detail="Conteúdo não encontrado")
    data = ContentOut.model_validate(item)
    data.has_access = await _has_access(db, item, current_user)
    if not data.has_access:
        data.file_url = ""
    else:
        data.file_url = await resolve_storage_url(item.file_url)
    return data


@router.post("/admin", response_model=ContentOut, status_code=status.HTTP_201_CREATED)
async def create_content(payload: ContentCreate, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    data = payload.model_dump()
    if data["status"] == ContentStatus.PUBLISHED:
        data["published_at"] = datetime.now(timezone.utc)
    item = Content(created_by=admin.id, **data)
    db.add(item)
    await db.commit()
    await db.refresh(item)
    result = ContentOut.model_validate(item)
    result.has_access = True
    return result


@router.post("/admin/upload")
async def upload_content_file(file: UploadFile = File(...), _: User = Depends(require_admin)):
    return {"file_url": await save_upload(file), "filename": file.filename}


@router.post("/admin/publish-with-file", response_model=ContentOut, status_code=status.HTTP_201_CREATED)
async def publish_with_file(
    title: str = Form(...),
    description: str = Form(...),
    category: str = Form(...),
    access_level: AccessLevel = Form(AccessLevel.FREE),
    price_cents: int = Form(0),
    is_featured: bool = Form(False),
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    file_url = await save_upload(file)
    suffix = (file.filename or "").rsplit(".", 1)[-1].lower()
    content_type = "video" if suffix in {"mp4", "mov", "webm"} else "audio" if suffix in {"mp3", "wav", "m4a"} else "pdf" if suffix == "pdf" else "image"
    item = Content(
        created_by=admin.id,
        title=title,
        description=description,
        category=category,
        content_type=content_type,
        access_level=access_level,
        price_cents=price_cents,
        file_url=file_url,
        status=ContentStatus.PUBLISHED,
        is_featured=is_featured,
        published_at=datetime.now(timezone.utc),
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    result = ContentOut.model_validate(item)
    result.has_access = True
    return result


@router.patch("/admin/{content_id}", response_model=ContentOut)
async def update_content(content_id: str, payload: ContentUpdate, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = await db.get(Content, content_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conteúdo não encontrado")
    data = payload.model_dump(exclude_unset=True)
    if data.get("status") == ContentStatus.PUBLISHED and not item.published_at:
        data["published_at"] = datetime.now(timezone.utc)
    for field, value in data.items():
        setattr(item, field, value)
    await db.commit()
    await db.refresh(item)
    result = ContentOut.model_validate(item)
    result.has_access = True
    return result


@router.delete("/admin/{content_id}", response_model=MessageResponse)
async def delete_content(content_id: str, _: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    item = await db.get(Content, content_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conteúdo não encontrado")
    item.status = ContentStatus.ARCHIVED
    await db.commit()
    return MessageResponse(message="Conteúdo arquivado")
