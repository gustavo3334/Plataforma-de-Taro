from __future__ import annotations

from app.services.tarot_engine import identify_theme


def local_ai_response(message: str, user_name: str | None = None) -> str:
    theme = identify_theme(message)
    name = user_name or "querida"
    openings = {
        "amor": "Percebo que essa questão toca expectativas, reciprocidade e segurança emocional.",
        "trabalho": "Essa situação pede visão estratégica e atenção ao que está sob seu controle.",
        "dinheiro": "O melhor caminho agora é unir intuição com organização financeira concreta.",
        "familia": "Aqui existem vínculos importantes, mas também limites que precisam ser respeitados.",
        "espiritual": "Sua sensibilidade está alta; vale desacelerar e diferenciar intuição de ansiedade.",
        "decisao": "A decisão fica mais clara quando você separa desejo, medo e fatos observáveis.",
        "geral": "Vou organizar essa questão de forma prática e acolhedora.",
    }
    return (
        f"{name}, {openings[theme]}\n\n"
        "Considere três pontos:\n"
        "1. O que já está comprovado pelos fatos?\n"
        "2. O que você está supondo por medo ou expectativa?\n"
        "3. Qual atitude protege sua paz sem tirar sua autonomia?\n\n"
        "Minha orientação é escolher um próximo passo pequeno, claro e reversível. Evite decisões impulsivas e preserve seus limites. "
        "Esta resposta é reflexiva e não substitui orientação médica, psicológica, jurídica ou financeira profissional."
    )
