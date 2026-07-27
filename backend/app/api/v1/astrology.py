from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_vip
from app.db.session import get_db
from app.models.entities import AstrologyProfile, User
from app.schemas.api import AstrologyProfileOut, AstrologyProfileUpsert, CompatibilityRequest

router = APIRouter(prefix="/astrology", tags=["Astrologia"])

SIGNS = [
    ((3, 21), (4, 19), "Áries"),
    ((4, 20), (5, 20), "Touro"),
    ((5, 21), (6, 20), "Gêmeos"),
    ((6, 21), (7, 22), "Câncer"),
    ((7, 23), (8, 22), "Leão"),
    ((8, 23), (9, 22), "Virgem"),
    ((9, 23), (10, 22), "Libra"),
    ((10, 23), (11, 21), "Escorpião"),
    ((11, 22), (12, 21), "Sagitário"),
    ((12, 22), (1, 19), "Capricórnio"),
    ((1, 20), (2, 18), "Aquário"),
    ((2, 19), (3, 20), "Peixes"),
]
ELEMENTS = {
    "Áries": "fogo", "Leão": "fogo", "Sagitário": "fogo",
    "Touro": "terra", "Virgem": "terra", "Capricórnio": "terra",
    "Gêmeos": "ar", "Libra": "ar", "Aquário": "ar",
    "Câncer": "água", "Escorpião": "água", "Peixes": "água",
}


def sun_sign(month: int, day: int) -> str:
    for start, end, sign in SIGNS:
        if start[0] == end[0]:
            if start <= (month, day) <= end:
                return sign
        elif (month, day) >= start or (month, day) <= end:
            return sign
    return "Não identificado"


@router.get("/me", response_model=AstrologyProfileOut)
async def get_profile(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    profile = await db.scalar(select(AstrologyProfile).where(AstrologyProfile.user_id == current_user.id))
    if not profile:
        raise HTTPException(status_code=404, detail="Mapa astral ainda não cadastrado")
    return profile


@router.put("/me", response_model=AstrologyProfileOut)
async def upsert_profile(payload: AstrologyProfileUpsert, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    profile = await db.scalar(select(AstrologyProfile).where(AstrologyProfile.user_id == current_user.id))
    data = payload.model_dump()
    data["sun_sign"] = sun_sign(payload.birth_date.month, payload.birth_date.day)
    if profile:
        for field, value in data.items():
            setattr(profile, field, value)
    else:
        profile = AstrologyProfile(user_id=current_user.id, **data)
        db.add(profile)
    current_user.birth_date = payload.birth_date
    current_user.birth_time = payload.birth_time
    current_user.birth_city = payload.birth_city
    await db.commit()
    await db.refresh(profile)
    return profile


@router.post("/compatibility")
async def compatibility(payload: CompatibilityRequest, _: User = Depends(require_vip)):
    first = payload.first_sign.title()
    second = payload.second_sign.title()
    if first not in ELEMENTS or second not in ELEMENTS:
        raise HTTPException(status_code=400, detail="Informe signos válidos em português")
    e1, e2 = ELEMENTS[first], ELEMENTS[second]
    score = 82 if e1 == e2 else 76 if {e1, e2} in [{"fogo", "ar"}, {"terra", "água"}] else 58
    return {
        "first_sign": first,
        "second_sign": second,
        "score": score,
        "summary": "Boa sintonia natural." if score >= 80 else "Compatibilidade positiva com diálogo." if score >= 70 else "A relação pede mais adaptação e respeito às diferenças.",
        "note": "Compatibilidade astrológica é interpretativa e não determina o resultado de uma relação.",
    }
