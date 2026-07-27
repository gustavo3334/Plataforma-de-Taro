from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.entities import Service, User, UserPlan, UserRole


DEFAULT_SERVICES = [
    ("1 Pergunta", "1-pergunta", 3000, "tarot", "Uma pergunta objetiva com leitura detalhada.", 20, False, False),
    ("3 Perguntas", "3-perguntas", 7500, "tarot", "Leitura aprofundada para até três perguntas.", 40, False, False),
    ("Conselho da Padilha", "conselho-padilha", 2700, "espiritual", "Conselho espiritual e orientação energética.", 15, False, False),
    ("Energia diária do seu amor", "energia-amor", 2700, "amor", "Energia do seu amor em relação a você.", 15, False, False),
    ("Tiragem Cruz", "tiragem-cruz", 3500, "tarot", "Passado, presente, desafio e conselho.", 30, False, False),
    ("Mini Mesa Real", "mini-mesa-real", 10000, "premium", "Leitura ampla com múltiplos campos da vida.", 60, False, False),
    ("Raio X: você, seu amor e rival", "raio-x-amor", 10000, "amor", "Análise das energias entre você, seu amor e rival.", 60, False, False),
    ("Tiragem completa com todas as cartas", "tiragem-completa", 25000, "premium", "Leitura completa de amor, trabalho, finanças, espiritualidade e futuro.", 90, False, False),
    ("Tiragem urgente — 1 pergunta objetiva", "tiragem-urgente", 5000, "urgente", "Atendimento prioritário com prazo máximo de uma hora.", 60, True, False),
    ("1 pergunta em vídeo", "pergunta-video", 5000, "video", "Resposta personalizada em vídeo vertical.", 30, False, True),
]


async def create_tables() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def seed_data() -> None:
    async with SessionLocal() as db:
        admin = await db.scalar(select(User).where(User.email == settings.default_admin_email.lower()))
        if not admin:
            db.add(
                User(
                    name=settings.default_admin_name,
                    email=settings.default_admin_email.lower(),
                    password_hash=hash_password(settings.default_admin_password),
                    role=UserRole.ADMIN,
                    plan=UserPlan.VIP,
                    is_active=True,
                    is_verified=True,
                )
            )

        for name, slug, price_cents, category, description, duration, urgent, video in DEFAULT_SERVICES:
            existing = await db.scalar(select(Service).where(Service.slug == slug))
            if not existing:
                db.add(
                    Service(
                        name=name,
                        slug=slug,
                        price_cents=price_cents,
                        category=category,
                        description=description,
                        estimated_minutes=duration,
                        is_urgent=urgent,
                        is_video=video,
                        is_active=True,
                    )
                )
        await db.commit()
