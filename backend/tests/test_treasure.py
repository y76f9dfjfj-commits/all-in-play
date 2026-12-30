from collections import Counter
from random import Random

import pytest

from backend.games.base import Action, Invalid, Settings
from backend.games.treasure import Treasure

PLAYERS = ("a", "b", "c", "d")


def _open(game: Treasure, player: str, kind: str, t: float) -> int:
    sector = game.sectors[player]
    index = next(
        i for i, cell in enumerate(sector.contents) if cell == kind and i not in sector.opened
    )
    game.act(player, Action(action="treasure_open", index=index), t)
    return index


@pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])
def test_fair_map(n: int) -> None:
    """Равные скрытые наборы, бюджеты и приватность на 500 воспроизводимых картах."""
    players = list(PLAYERS[:n])
    for seed in range(500):
        cfg = Settings(level=seed % 3, competitive=bool(seed % 2))
        game = Treasure(players, cfg, seed)
        assert game.sectors == Treasure(players, cfg, seed).sectors
        hard = cfg.level == 2
        assert game.target == n * (13 if hard else 8)
        for p in players:
            private = game.private(p)
            assert private["budget"] == (16 if hard else 10)
            cells = game.sectors[p].contents
            assert Counter(cells) == Counter(
                camp=1,
                coin=8 if hard else 5,
                gem=3 if hard else 2,
                relic=2 if hard else 1,
                compass=5 if hard else 3,
                gift=3 if hard else 2,
                sock=2 if hard else 1,
                knot=1,
            )
            assert set(game.public()["revealedMap"][p]) == {"camp", "closed"}
            assert set(private["ownCells"]) == {"camp", "closed", "hint"}
            assert private["ownCells"].count("hint") == 1
            assert cells[private["ownCells"].index("hint")] in ("coin", "gem", "relic")
            assert "contents" not in private


def test_rejections() -> None:
    """Защита границ, собственности, интервала между действиями и дублей."""
    g = Treasure(["a", "b"], Settings(), 18)
    i = _open(g, "a", "relic", 0)
    original = g.private("a")
    j = original["ownCells"].index("closed")
    for invalid, t in [
        (Action(action="treasure_open", index=i), 1.0),
        (Action(action="treasure_open", index=-1), 2.0),
        (Action(action="treasure_open", index=j, key="b"), 3.0),
        (Action(action="treasure_open", index=j), 0.49),
    ]:
        with pytest.raises(Invalid):
            g.act("a", invalid, t)
    assert g.private("a") == original and g.score == 3
    g.act("a", Action(action="treasure_open", index=j), 0.5)
    assert g.private("a")["budget"] == 8
    g.advance(g.deadline)
    with pytest.raises(Invalid):
        _open(g, "b", "coin", g.deadline)


def test_puzzles() -> None:
    """Только верное решение текущей загадки выдаёт монету или ход."""
    game = Treasure(["a", "b"], Settings(), 9)
    _open(game, "b", "knot", 0)
    task = game.private("b")["puzzle"]
    wrong = next(x for x in task["options"] if x != task["target"])
    game.act("b", Action(action="treasure_solve_bonus", value=wrong, version=task["version"]), 1)
    assert game.score == 0
    solve = Action(action="treasure_solve_bonus", value=task["target"], version=task["version"])
    game.act("b", solve, 2)
    assert game.score == 1
    with pytest.raises(Invalid):
        game.act("b", solve, 2)
    assert game.score == 1
    for i, kind in enumerate(["coin"] * 5 + ["gem"] * 2 + ["relic", "sock"]):
        _open(game, "b", kind, i + 3)
    assert game.private("b")["budget"] == 0
    with pytest.raises(Invalid):
        _open(game, "b", "gift", 13)
    for i in range(2):
        task = game.private("b")["puzzle"]
        with pytest.raises(Invalid):
            game.act("b", solve, 14 + i * 2)
        solve = Action(action="treasure_solve_bonus", value=task["target"], version=task["version"])
        game.act("b", solve, 14 + i * 2)
        assert game.private("b")["budget"] == 1
        _open(game, "b", "gift", 15 + i * 2)
    assert not game.private("b")["puzzle"]
    assert game.private("b")["budget"] == 0
    _open(game, "a", "gift", 20)
    assert game.score == 14


@pytest.mark.parametrize("competitive", [False, True], ids=["team", "race"])
def test_gift(competitive: bool) -> None:
    """Подарок не уходит отправителю, в соревновании выгода симметрична."""
    game = Treasure(["a", "b"], Settings(competitive=competitive), 42)
    _open(game, "a", "gift", 0)
    event = game.public()["gift"]
    assert event["source"] == "a" and event["recipient"] == "b"
    assert game.private("b")["ownCells"].count("hint") == 2
    assert game.private("a")["ownCells"].count("hint") == 1 + competitive
    assert "hint" not in game.public()["revealedMap"]["b"]


@pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])
def test_simulation(n: int) -> None:
    """Один медленный игрок, 15% ошибок в пазлах и выбор тайников только по DTO."""
    players = list(PLAYERS[:n])
    wins = 0
    for seed in range(50):
        g = Treasure(players, Settings(), seed)
        rng = Random(seed + 1000)
        events = dict.fromkeys(players, 0.0)
        for _ in range(300):
            p = min(events, key=lambda pid: events[pid])
            t = events[p]
            g.advance(t)
            if g.stage != "active" or g.done:
                break
            view = g.private(p)
            task = view["puzzle"]
            if task:
                choice = (
                    next(x for x in task["options"] if x != task["target"])
                    if rng.random() < 0.15
                    else task["target"]
                )
                g.act(
                    p,
                    Action(action="treasure_solve_bonus", version=task["version"], value=choice),
                    t,
                )
            elif view["budget"]:
                cells = view["ownCells"]
                choices = [i for i, x in enumerate(cells) if x == "closed"]
                i = cells.index("hint") if "hint" in cells else rng.choice(choices)
                g.act(p, Action(action="treasure_open", index=i), t)
            events[p] += rng.uniform(3, 6) if p == "a" else rng.uniform(1, 3)
            for s in g.sectors.values():
                assert 0 <= s.budget <= len(s.contents) - len(s.opened)
                assert not s.hints.intersection(s.opened)
        assert g.stage == "reveal" and t < 180
        wins += int(g.score >= g.target)
        assert g.score <= 15 * n
    assert wins >= 40
