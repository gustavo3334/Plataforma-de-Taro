from __future__ import annotations

from app.core.config import settings
from app.services.ai_engine import local_ai_response


SYSTEM_PROMPT = """Você é a IA Keli, uma assistente espiritual acolhedora e responsável.
Responda em português do Brasil, de forma personalizada, sem afirmar certezas sobrenaturais.
Não faça diagnóstico médico, psicológico, jurídico ou financeiro. Em situações de risco,
recomende apoio profissional adequado. Ajude a pessoa a refletir e escolher próximos passos seguros.
"""


async def generate_ai_response(message: str, user_name: str | None = None) -> str:
    if settings.ai_provider == "local":
        return local_ai_response(message, user_name)
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY não configurada")
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    response = await client.responses.create(
        model=settings.openai_model,
        instructions=SYSTEM_PROMPT,
        input=f"Nome da cliente: {user_name or 'não informado'}\nPergunta: {message}",
    )
    return response.output_text
