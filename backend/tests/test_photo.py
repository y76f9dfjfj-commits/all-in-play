import pytest

from backend.games.base import Action, Settings
from backend.games.creature import Creature
from backend.games.photo import Photo


@pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])
def test_photo(n: int) -> None:
    """Фиксация при четырёх масштабах и полноценная сборка персонажа."""
    players = list("abcd")[:n]
    for seed in range(500):
        g = Photo(players, Settings(), seed)
        assert len({c.file for c in g.photos}) == 8
        stage = seed % 4
        for _ in range(stage):
            g.advance(g.deadline)
        for p in players:
            assert "answer" not in g.public()
            g.act(p, Action(action="photo_choose", value=g.card.answer), g.deadline - 1)
            g.act(p, Action(action="photo_lock"), g.deadline - 1)
        assert g.score == (4 - stage) * n
        c = Creature(players, Settings(), seed)
        c.advance(200)
        assert c.done and len(c.archive) == 3
        assert all(len(item["parts"]) == 4 for item in c.archive)
