from app.services.tarot_engine import draw_cards, identify_theme, interpret


def test_theme_detection():
    assert identify_theme("Ele ainda sente amor por mim?") == "amor"
    assert identify_theme("Vou conseguir um novo emprego?") == "trabalho"


def test_contextual_draw_is_deterministic():
    first_theme, first_cards = draw_cards("Ele ainda pensa em mim?", "user-1", "love", "tarot")
    second_theme, second_cards = draw_cards("Ele ainda pensa em mim?", "user-1", "love", "tarot")
    assert first_theme == second_theme == "amor"
    assert first_cards == second_cards
    assert len(first_cards) == 3
    text = interpret("Ele ainda pensa em mim?", first_theme, first_cards)
    assert "Pergunta analisada" in text
    assert first_cards[0]["name"] in text
