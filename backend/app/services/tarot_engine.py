from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from typing import Any


THEMES = {
    "amor": ["amor", "namorado", "namorada", "relacionamento", "voltar", "reconciliação", "sentimento", "ex", "rival", "casamento", "paixão", "pensa", "saudade"],
    "trabalho": ["trabalho", "emprego", "carreira", "chefe", "empresa", "promoção", "negócio", "profissão"],
    "dinheiro": ["dinheiro", "financeiro", "dívida", "venda", "lucro", "renda", "investimento", "pagar"],
    "familia": ["família", "mãe", "pai", "filho", "filha", "irmão", "casa"],
    "espiritual": ["espiritual", "energia", "proteção", "orixá", "guia", "sonho", "intuição", "oração"],
    "decisao": ["decidir", "escolha", "devo", "caminho", "opção", "mudança", "mudar"],
}

TAROT_CARDS = [
    {"name": "O Louco", "themes": ["decisao", "trabalho"], "light": "novo começo, coragem e abertura ao inesperado", "shadow": "impulsividade e falta de planejamento"},
    {"name": "O Mago", "themes": ["trabalho", "dinheiro", "decisao"], "light": "iniciativa, poder pessoal e capacidade de realizar", "shadow": "manipulação ou promessas sem ação"},
    {"name": "A Sacerdotisa", "themes": ["amor", "espiritual"], "light": "intuição, silêncio fértil e percepção do que não foi dito", "shadow": "segredos, distância e passividade"},
    {"name": "A Imperatriz", "themes": ["amor", "familia", "dinheiro"], "light": "afeto, crescimento, abundância e cuidado", "shadow": "carência, excesso de proteção ou apego"},
    {"name": "O Imperador", "themes": ["trabalho", "dinheiro", "familia"], "light": "estrutura, estabilidade e liderança", "shadow": "rigidez, controle e autoritarismo"},
    {"name": "Os Enamorados", "themes": ["amor", "decisao"], "light": "conexão, escolha alinhada e reciprocidade", "shadow": "indecisão, triângulos e conflito de valores"},
    {"name": "O Carro", "themes": ["trabalho", "decisao"], "light": "avanço, foco e conquista por disciplina", "shadow": "pressa, disputa e direção confusa"},
    {"name": "A Justiça", "themes": ["decisao", "trabalho", "dinheiro"], "light": "equilíbrio, verdade e consequência justa", "shadow": "frieza, cobrança e resultado de escolhas anteriores"},
    {"name": "O Eremita", "themes": ["espiritual", "amor", "decisao"], "light": "reflexão, maturidade e busca de respostas internas", "shadow": "isolamento e demora"},
    {"name": "A Roda da Fortuna", "themes": ["trabalho", "dinheiro", "amor"], "light": "mudança de ciclo, oportunidade e movimento", "shadow": "instabilidade e dependência do acaso"},
    {"name": "A Força", "themes": ["amor", "trabalho", "espiritual"], "light": "autocontrole, coragem e firmeza emocional", "shadow": "orgulho, repressão ou desgaste"},
    {"name": "O Enforcado", "themes": ["amor", "decisao"], "light": "pausa necessária e nova perspectiva", "shadow": "estagnação, espera e sacrifício sem retorno"},
    {"name": "A Morte", "themes": ["amor", "trabalho", "decisao"], "light": "encerramento transformador e renascimento", "shadow": "resistência a uma mudança inevitável"},
    {"name": "A Temperança", "themes": ["amor", "familia", "espiritual"], "light": "harmonia, cura gradual e diálogo", "shadow": "lentidão e necessidade de ajustes"},
    {"name": "O Diabo", "themes": ["amor", "dinheiro"], "light": "magnetismo, desejo e consciência dos próprios impulsos", "shadow": "apego, ciúme, dependência ou controle"},
    {"name": "A Torre", "themes": ["amor", "trabalho", "decisao"], "light": "verdade libertadora e quebra de estruturas frágeis", "shadow": "ruptura, choque e instabilidade"},
    {"name": "A Estrela", "themes": ["amor", "espiritual", "trabalho"], "light": "esperança, inspiração e recuperação", "shadow": "idealização e expectativa distante"},
    {"name": "A Lua", "themes": ["amor", "espiritual"], "light": "sensibilidade, sonhos e intuição profunda", "shadow": "confusão, medo, ilusão ou informação incompleta"},
    {"name": "O Sol", "themes": ["amor", "trabalho", "familia"], "light": "clareza, alegria, sucesso e verdade", "shadow": "exposição excessiva ou ego"},
    {"name": "O Julgamento", "themes": ["amor", "decisao", "espiritual"], "light": "chamado, reconciliação consciente e renascimento", "shadow": "culpa, cobrança e repetição do passado"},
    {"name": "O Mundo", "themes": ["trabalho", "amor", "dinheiro"], "light": "conclusão, realização e expansão", "shadow": "ciclo incompleto ou medo de avançar"},
]

CIGANO_CARDS = [
    {"name": "O Cavaleiro", "themes": ["amor", "trabalho"], "light": "notícias, aproximação e movimento", "shadow": "pressa e instabilidade"},
    {"name": "O Trevo", "themes": ["dinheiro", "trabalho"], "light": "oportunidade rápida e sorte pequena", "shadow": "chance passageira"},
    {"name": "O Navio", "themes": ["trabalho", "decisao"], "light": "mudança, viagem e expansão", "shadow": "distância e demora"},
    {"name": "A Casa", "themes": ["familia", "dinheiro"], "light": "segurança, família e base sólida", "shadow": "acomodação e fechamento"},
    {"name": "A Árvore", "themes": ["espiritual", "familia"], "light": "crescimento, saúde emocional e raízes", "shadow": "processo lento"},
    {"name": "As Nuvens", "themes": ["amor", "decisao"], "light": "mudança de percepção", "shadow": "dúvidas, confusão e instabilidade"},
    {"name": "A Serpente", "themes": ["amor", "trabalho"], "light": "estratégia e inteligência", "shadow": "rivalidade, ciúme ou manipulação"},
    {"name": "O Coração", "themes": ["amor"], "light": "afeto, paixão e abertura emocional", "shadow": "idealização e vulnerabilidade"},
    {"name": "A Aliança", "themes": ["amor", "trabalho"], "light": "compromisso, contrato e união", "shadow": "acordo desequilibrado"},
    {"name": "A Chave", "themes": ["decisao", "trabalho", "espiritual"], "light": "solução, desbloqueio e certeza", "shadow": "responsabilidade pela decisão"},
    {"name": "O Sol", "themes": ["amor", "trabalho", "dinheiro"], "light": "sucesso, clareza e vitalidade", "shadow": "excesso de confiança"},
    {"name": "A Lua", "themes": ["amor", "espiritual"], "light": "romance, reconhecimento e sensibilidade", "shadow": "fantasia e oscilação"},
]

POSITIONS = {
    "one_card": ["Energia central"],
    "three_cards": ["Situação atual", "Desafio", "Conselho"],
    "love": ["Você", "A outra pessoa", "Tendência"],
    "work": ["Cenário", "Oportunidade", "Próximo passo"],
    "spiritual": ["Energia", "Aprendizado", "Proteção"],
}


def identify_theme(question: str) -> str:
    normalized = question.casefold()
    scores = {theme: sum(1 for keyword in words if keyword in normalized) for theme, words in THEMES.items()}
    return max(scores, key=scores.get) if max(scores.values(), default=0) > 0 else "geral"


def _rng(question: str, user_id: str, spread: str) -> random.Random:
    seed = hashlib.sha256(f"{question}|{user_id}|{spread}".encode()).hexdigest()
    return random.Random(int(seed[:16], 16))


def draw_cards(question: str, user_id: str, spread: str, deck: str) -> tuple[str, list[dict[str, Any]]]:
    theme = identify_theme(question)
    cards_source = CIGANO_CARDS if deck == "cigano" else TAROT_CARDS
    positions = POSITIONS.get(spread, POSITIONS["three_cards"])
    weighted = [card for card in cards_source if theme in card["themes"]]
    pool = weighted + cards_source
    rng = _rng(question, user_id, spread)
    selected: list[dict[str, Any]] = []
    used: set[str] = set()
    for position in positions:
        candidates = [card for card in pool if card["name"] not in used]
        card = rng.choice(candidates)
        used.add(card["name"])
        reversed_card = rng.random() < 0.22
        selected.append(
            {
                "name": card["name"],
                "position": position,
                "orientation": "invertida" if reversed_card else "normal",
                "meaning": card["shadow"] if reversed_card else card["light"],
            }
        )
    return theme, selected


def interpret(question: str, theme: str, cards: list[dict[str, Any]]) -> str:
    card_lines = "\n".join(
        f"• {card['position']} — {card['name']} ({card['orientation']}): {card['meaning']}." for card in cards
    )
    central = cards[0]
    tension = cards[1] if len(cards) > 1 else cards[0]
    advice = cards[-1]
    theme_intro = {
        "amor": "A leitura mostra que a situação afetiva precisa ser observada tanto pelo vínculo emocional quanto pelos comportamentos concretos.",
        "trabalho": "A leitura aponta para decisões práticas, posicionamento profissional e aproveitamento consciente das oportunidades.",
        "dinheiro": "A leitura pede equilíbrio entre desejo, planejamento e segurança financeira.",
        "familia": "A leitura destaca vínculos, limites e a necessidade de diálogo dentro da estrutura familiar.",
        "espiritual": "A leitura convida à escuta interior, proteção emocional e discernimento espiritual.",
        "decisao": "A leitura indica que a melhor escolha nasce da combinação entre clareza, tempo e responsabilidade.",
        "geral": "A leitura revela a energia dominante, o ponto de atenção e o caminho mais construtivo para o momento.",
    }[theme]
    return (
        f"Pergunta analisada: {question}\n\n"
        f"Resposta direta: {theme_intro} A carta {central['name']} coloca como energia principal {central['meaning']}. "
        f"O ponto que exige mais atenção é indicado por {tension['name']}: {tension['meaning']}. "
        f"Como orientação, {advice['name']} sugere {advice['meaning']}.\n\n"
        f"Cartas da tiragem:\n{card_lines}\n\n"
        "Próximo passo: evite agir somente por ansiedade. Observe fatos, converse com clareza quando for seguro e use a leitura como ferramenta de reflexão, não como certeza absoluta sobre o futuro."
    )
