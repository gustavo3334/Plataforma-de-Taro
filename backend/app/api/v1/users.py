from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models.entities import RefreshToken, User, utcnow
from app.schemas.api import ChangePasswordRequest, MessageResponse, UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["Usuários"])


@router.get("/me", response_model=UserOut)
async def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserOut)
async def update_profile(payload: UserUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    data = payload.model_dump(exclude_unset=True)
    if "phone" in data and data["phone"]:
        duplicate = await db.scalar(select(User).where(User.phone == data["phone"], User.id != current_user.id))
        if duplicate:
            raise HTTPException(status_code=409, detail="Telefone já cadastrado")
    for field, value in data.items():
        setattr(current_user, field, value)
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.post("/me/change-password", response_model=MessageResponse)
async def change_password(payload: ChangePasswordRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Senha atual incorreta")
    current_user.password_hash = hash_password(payload.new_password)
    active_tokens = await db.scalars(select(RefreshToken).where(
        RefreshToken.user_id == current_user.id,
        RefreshToken.revoked_at.is_(None),
    ))
    for token_row in active_tokens:
        token_row.revoked_at = utcnow()
    await db.commit()
    return MessageResponse(message="Senha atualizada. Faça login novamente nos seus dispositivos.")


@router.delete("/me", response_model=MessageResponse)
async def delete_my_account(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    current_user.is_active = False
    current_user.email = f"deleted-{current_user.id}@invalid.local"
    current_user.phone = None
    current_user.name = "Conta excluída"
    current_user.avatar_url = None
    current_user.notification_preferences = {}
    await db.commit()
    return MessageResponse(message="Conta desativada e dados principais anonimizados")
