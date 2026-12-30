import pytest

from backend.games.base import Action, Settings
from backend.games.memory import Memory
from backend.games.news import News


@pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])
def test_content(n: int) -> None:
    """На всех составах четыре роли и одинаковое число клеток."""
    players = list("abcd")[:n]
    for seed in range(500):
        cfg = Settings(level=seed % 3)
        news = News(players, cfg, seed)
        for _ in range(3):
            assert len({k for v in news.views.values() for k in v["choices"]}) == 4
            assert "item" not in news.public()
            news.advance(news.deadline)
            assert news.board["item"]["title"]
            news.advance(news.deadline)
        assert news.done and len(news.archive) == 3
        m = Memory(players, cfg, seed)
        assert len(set(m.cards)) == len(m.cards)
        m.advance(m.deadline)
        assert "preview" not in m.public()
        for p in players:
            assert len(m.views[p]["cells"]) == 3 + cfg.level
            for i in m.views[p]["cells"]:
                m.act(p, Action(action="memory_place", index=i, value=m.cards[i]), m.deadline - 1)
            m.act(p, Action(action="memory_lock"), m.deadline - 1)
        assert m.score == n * (3 + cfg.level)
