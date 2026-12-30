from random import Random

import pytest

from backend.games.base import Action, Invalid, Settings, View
from backend.games.factory import Factory


def _send(g: Factory, p: str, t: float, miss: bool = False) -> Action:
    task = g.private(p)["currentTask"]
    answer = task["targetOption"]
    value = next(x for x in task["options"] if x != answer) if miss else answer
    a = Action(
        action="factory_reserve" if task["station"] == 4 else "factory_choose",
        key=task["key"],
        version=task["version"],
        value=value,
    )
    g.act(p, a, t)
    return a


@pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])
def test_seeded_factory(n: int) -> None:
    """Состав и роли сохраняют все операции, каждый начинает с задачей."""
    for seed in range(500):
        players = list("abcd")[:n]
        cfg = Settings(
            level=seed % 3,
            pace=seed // 3 % 3,
            duration=180 if seed % 3 == 0 else 240 if seed % 3 == 1 else 300,
        )
        g = Factory(players, cfg, seed, seed)
        assert g.public()["queueDepths"] == [2, 2, 2, 2]
        assert sorted(i for p in players for i in g.private(p)["assignedStations"]) == list(
            range(4)
        )
        for p in players:
            task = g.private(p)["currentTask"]
            assert task["station"] in g.private(p)["assignedStations"]
            assert task["targetOption"] in task["options"]
            assert len(set(task["options"])) == (3 if n == 2 else 3 + cfg.level)
        assert "targetOption" not in str(g.public())
        assert g.deadline == cfg.duration
        assert g.score == 0


def test_revisions_and_repair() -> None:
    """Чужая задача отклоняется, ошибка поправима, дубли не засчитываются."""
    g = Factory(list("abcd"), Settings(), 123)
    first = g.private("d")["currentTask"]
    stale = _send(g, "d", 1, True)
    with pytest.raises(Invalid):
        g.act("d", stale, 1)
    _send(g, "d", 2, True)
    after = g.private("d")["currentTask"]
    assert after["key"] == first["key"] and after["hint"]
    assert g.score == 0
    a = _send(g, "d", 3)
    with pytest.raises(Invalid):
        g.act("d", a, 3)
    with pytest.raises(Invalid):
        g.act("a", a, 3)
    assert g.score == 1
    assert len(g.public()["finished"][0]["parts"]) == 4
    g.advance(180)
    assert g.stage == "reveal"
    with pytest.raises(Invalid):
        _send(g, "d", 180)
    g.advance(186)
    assert g.done


def test_reserve() -> None:
    """Три подбора дают ровно один бонус, обычная работа прерывает резерв."""
    g = Factory(list("abcd"), Settings(), 123)
    _send(g, "d", 1)
    _send(g, "d", 2)
    a = _send(g, "d", 3)
    with pytest.raises(Invalid):
        g.act("d", a, 3)
    g.advance(4.99)
    assert g.private("d")["currentTask"] is None
    for t in (5, 7):
        g.advance(t)
        _send(g, "d", t)
    assert g.public()["reserveBonus"] == 1 and g.score == 2
    g.advance(9)
    _send(g, "c", 9)
    assert g.private("d")["currentTask"]["station"] == 3


def test_backpressure() -> None:
    """Заблокированная упаковка не теряет продукцию."""
    g = Factory(list("abcd"), Settings(pace=1), 101)
    for t in range(1, 151):
        g.advance(t)
        for p in "abc":
            task = g.private(p)["currentTask"]
            if task and task["station"] != 4:
                _send(g, p, t)
        depths = g.public()["queueDepths"]
        assert max(depths) <= 6 and sum(depths) <= 24
    assert depths == [6, 6, 6, 6]
    for i in range(24):
        for p in "abcd":
            task = g.private(p)["currentTask"]
            if task and task["station"] != 4:
                _send(g, p, 150 + i * 0.5)
    assert g.score == 24 and not sum(g.public()["queueDepths"])


def _simulate(n: int, seed: int, slow: bool) -> tuple[int, float]:
    rng = Random(seed)
    g = Factory(list("abcd")[:n], Settings(), seed, seed)
    schedule = {p: rng.uniform(1, 3) for p in g.players}
    opportunities = clicks = 0
    completed: set[tuple[str, int]] = set()
    while (t := min(schedule.values())) < g.deadline:
        g.advance(t)
        p = min(schedule, key=lambda k: schedule[k])
        schedule[p] += rng.uniform(3, 6) if slow and p == "a" else rng.uniform(1, 3)
        task: View | None = g.private(p)["currentTask"]
        opportunities += 1
        if task:
            clicks += 1
            miss = rng.random() < 0.15
            _send(g, p, t, miss)
            if task["station"] != 4 and not miss:
                key = task["key"], task["station"]
                assert key not in completed
                completed.add(key)
    assert g.score == sum(st == 3 for _, st in completed)
    return g.score - g.target, clicks / opportunities


@pytest.mark.parametrize("n", [2, 3, 4], ids=["pair", "trio", "four"])
@pytest.mark.parametrize("slow", [False, True], ids=["typical", "slow"])
def test_simulation(n: int, slow: bool) -> None:
    """Учитываем 15% ошибок, интервалы 1–3 с и замедление одного игрока до 3–6 с."""
    runs = [_simulate(n, seed, slow) for seed in range(20)]
    assert sum(margin >= 0 for margin, _ in runs) >= 15
    assert sum(active for _, active in runs) / len(runs) >= 0.85
