from random import Random

import pytest

from backend.games.base import Action, Invalid, Settings
from backend.games.potion import Potion

COUNTS = pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])


def _new(n: int, level: int = 0, seed: int = 1, rotation: int = 0) -> Potion:
    return Potion(list("abcd")[:n], Settings(level=level, pace=1), seed, rotation)


def _pour(game: Potion, p: str, wrong: bool = False) -> Action:
    private = game.private(p)
    task = private["pendingSlots"][0]
    value = task["ingredient"]
    if wrong:
        value = next(x for x in private["allowedIngredients"][task["group"]] if x != value)
    return Action(
        action="potion_add",
        key=task["key"],
        index=task["index"],
        version=task["version"],
        value=value,
    )


@COUNTS
def test_available(n: int) -> None:
    """Каждый рецепт разрешим и распределяет задачи по всем игрокам."""
    for seed in range(500):
        g = _new(n, seed % 3, seed, seed % n)
        assert len(g.public()["cauldrons"]) == min(n, 3)
        assert "assignedGroups" not in g.public()
        assert "version" not in str(g.public())
        assert g.target == 8 + 2 * n - 2 * (seed % 3)
        assert g.private(g.players[seed % n])["pendingSlots"]
        count = 0
        for p in g.players:
            v = g.private(p)
            slots = [s for s in v["pendingSlots"] if s["key"] == "A"]
            assert slots
            count += len(slots)
            for s in slots:
                assert s["ingredient"] in v["allowedIngredients"][s["group"]]
                g.act(p, _pour(g, p), 1)
        assert n == count if g.level == 0 else 4 <= count <= 4 + (g.level == 2) * 2
        assert g.score == 1


def test_double_rotation() -> None:
    """Двойная роль переходит по кругу, простые рецепты чередуют группы."""
    for i, p in enumerate("abc"):
        g = _new(3, rotation=i)
        v = g.private(p)
        assert len(v["assignedGroups"]) == 2
        x, y, z = v["pendingSlots"]
        assert x["group"] == z["group"] != y["group"]


def test_stale_and_hint() -> None:
    """Две ошибки подсказывают вариант, дубли не увеличивают счёт."""
    g = _new(2)
    a = _pour(g, "a")
    b = _pour(g, "b")
    with pytest.raises(Invalid):
        g.act("b", a, 1)
    g.act("a", a, 1)
    with pytest.raises(Invalid):
        g.act("a", a, 1)
    for _ in range(2):
        g.act("b", _pour(g, "b", True), 1)
    assert g.private("b")["pendingSlots"][0]["hint"]
    assert g.public()["cauldrons"][0]["slots"][a.index]["filled"]
    g.act("b", b, 1)
    with pytest.raises(Invalid, match="STALE_TASK"):
        g.act("b", b, 1)
    assert g.score == 1
    g.advance(g.deadline)
    with pytest.raises(Invalid):
        g.act("a", _pour(g, "a"), g.deadline)
    assert g.done


def test_sparks() -> None:
    """Искры ограничены по времени и не подменяют основную задачу."""
    g = _new(2)

    def pair() -> Action:
        task = g.private("a")["optionalSparkTask"]
        choices = task["choices"]
        i, j = next((i, j) for i in range(3) for j in range(i + 1, 3) if choices[i] == choices[j])
        return Action(action="potion_spark", index=i, key=str(j), version=task["version"])

    for _ in range(2):
        g.act("a", _pour(g, "a"), 1)
    g.act("a", pair(), 1)
    second = pair()
    with pytest.raises(Invalid):
        g.act("a", second, 3.99)
    g.act("a", second, 4)
    assert g.public()["sparks"] == 2 and g.score == 0
    g.act("b", _pour(g, "b"), 4.1)
    assert g.private("a")["optionalSparkTask"] is None


@COUNTS
def test_simulation(n: int) -> None:
    """Медленный участник, ошибки и быстрые партнёры сохраняют достижимую цель."""
    for seed in range(12):
        rng = Random(seed)
        g = _new(n, seed % 3, seed)
        turns = dict.fromkeys(g.players, 1.0)
        while min(turns.values()) < g.deadline:
            player = min(g.players, key=turns.__getitem__)
            t = turns[player]
            v = g.private(player)
            assert v["pendingSlots"] or v["optionalSparkTask"]
            if v["pendingSlots"]:
                g.act(player, _pour(g, player, rng.random() < 0.18), t)
            turns[player] += rng.uniform(3, 6) if player == "a" and seed % 2 else rng.uniform(1, 3)
        if g.level == 0:
            assert g.score >= g.target
        assert g.score > 0
