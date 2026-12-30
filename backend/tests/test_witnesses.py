import pytest

from backend.games.base import Action, Settings
from backend.games.witnesses import Witnesses


@pytest.mark.parametrize("n", [2, 3, 4])
@pytest.mark.parametrize("level", [0, 1, 2])
def test_witnesses(n: int, level: int) -> None:
    players = list("abcd")[:n]
    for seed in range(500):
        g = Witnesses(players, Settings(level=level), seed)
        for _ in range(4):
            g.advance(g.deadline)
            assert g.stage == "observe"
            g.advance(g.deadline)
            assert g.stage == "answer" and "scene" not in g.public()
            assert sum(len(g.private(p)["questions"]) for p in players) == 4
            for p in players:
                for q in g.private(p)["questions"]:
                    assert sum(o["id"] == g.correct[q["id"]] for o in q["options"]) == 1
                    g.act(
                        p,
                        Action(action="answer", questionId=q["id"], optionId=g.correct[q["id"]]),
                        g.deadline - 1,
                    )
                g.act(p, Action(action="confirm"), g.deadline - 1)
            assert g.stage == "reveal"
            g.advance(g.deadline)
        assert g.done and g.score == 16


def test_pause_and_timeout() -> None:
    g = Witnesses(["a", "b"], Settings(), 1)
    g.advance(3)
    g.pause_observation(5)
    assert "scene" not in g.public()
    g.advance(8)
    assert g.deadline == 23
    g.advance(23)
    g.availability({"a"}, 24)
    assert len(g.private("a")["questions"]) == 4
    g.advance(g.deadline)
    assert g.stage == "reveal" and g.score == 0
