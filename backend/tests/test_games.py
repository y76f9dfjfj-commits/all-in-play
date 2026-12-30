import pytest

from backend.games.base import Action, Invalid, Settings
from backend.games.sync import Sync


@pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])
def test_sync(n: int) -> None:
    """Все видят один общий символ, ответ скрыт до последнего подтверждения."""
    players = list("abcd")[:n]
    for seed in range(500):
        game = Sync(players, Settings(level=seed % 3), seed)
        previous = None
        for i in range(5):
            cards = [set(game.private(p)["options"]) for p in players]
            (answer,) = set.intersection(*cards)
            assert all(len(c) == 4 + 2 * (seed % 3) for c in cards)
            assert answer != previous
            previous = answer
            for p in players:
                assert "answer" not in game.public()
                game.act(p, Action(action="select_option", value=answer), 0)
                game.act(p, Action(action="confirm"), 0)
            assert game.public()["answer"] == answer
            assert game.score == i + 1
            game.advance(game.deadline)
        assert game.done


def test_missing() -> None:
    """Проверяем отказ для неизвестной карточки и пустой ответ."""
    g = Sync(["a", "b"], Settings(), 1)
    with pytest.raises(Invalid):
        g.act("a", Action(action="select_option", value="?"), 0)
    g.advance(g.deadline)
    assert g.score == 0 and g.stage == "reveal"
