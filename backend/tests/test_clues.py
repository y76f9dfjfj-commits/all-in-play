import json
from itertools import combinations
from pathlib import Path

import pytest

from backend.games.base import Action, Invalid, Settings
from backend.games.clues import CARDS, CONTENT, Clues
from backend.room import Room


def _choose(g: Clues, p: str, option: str, t: float = 1) -> None:
    g.act(p, Action(action="select_option", optionId=option), t)
    g.act(p, Action(action="confirm"), t)


def test_content() -> None:
    """Все уровни однозначны, одиночные признаки неоднозначны, названия скрыты."""
    assert len(CARDS) >= 40 and len({c.category for c in CARDS}) >= 5
    for c in CARDS:
        for clue in c.clues:
            assert all(
                word[:5].lower() not in clue.lower() for word in c.name.split() if len(word) >= 4
            )
        for keys in (c.easyDistractors, c.distractors, c.hardDistractors):
            options = [c, *(CONTENT[k] for k in keys)]
            assert [o.id for o in options if o.properties == c.properties] == [c.id]
            for i, prop in enumerate(c.properties):
                assert sum(o.properties[i] == prop for o in options) >= 2

        def similarity(keys: list[str], properties: tuple[str, ...] = c.properties) -> int:
            return sum(sum(a == b for a, b in zip(properties, CONTENT[k].properties)) for k in keys)

        assert similarity(c.hardDistractors) > similarity(c.distractors)


@pytest.mark.parametrize("n", [2, 3, 4], ids=["two", "three", "four"])
@pytest.mark.parametrize("level", [0, 1, 2], ids=["easy", "normal", "hard"])
def test_distribution_round_and_privacy(n: int, level: int) -> None:
    """500 seed на состав и сложность: роли, пять уникальных предметов и потолок очков."""
    players = list("abcd")[:n]
    for seed in range(500):
        g = Clues(players, Settings(level=level), seed)
        seen: set[str] = set()
        for index in range(5):
            assert g.card.id not in seen
            seen.add(g.card.id)
            public = g.public()
            assert not ({"answer", "clues", "properties", "selectedId"} & public.keys())
            assert len(public["options"]) == (4 if level == 0 else 6)
            private = [g.private(p)["myClues"] for p in players]
            assert sorted(map(len, private)) == {2: [2, 2], 3: [1, 1, 2], 4: [1, 1, 1, 1]}[n]
            assert sorted(clue for clues in private for clue in clues) == sorted(g.card.clues)
            assert all(not set(a) & set(b) for a, b in combinations(private, 2))
            if n == 3:
                assert len(private[index % 3]) == 2
            for p in players:
                _choose(g, p, g.card.id, g.deadline - 1)
            assert g.stage == "reveal" and g.score == index + 1
            assert g.public()["answer"]["id"] == g.card.id
            assert g.public()["clues"] == list(g.card.clues)
            g.advance(g.deadline)
        assert g.done and g.result()["score"] == g.result()["maximum"] == 5


def test_disagreement_and_two_attempts() -> None:
    """Разные голоса не расходуют попытку, неверное совпадение убирает вариант."""
    g = Clues(["a", "b"], Settings(), 1)
    wrong = next(o["id"] for o in g.options if o["id"] != g.card.id)
    _choose(g, "a", wrong)
    _choose(g, "b", g.card.id)
    assert g.public()["disagree"] and g.attempts == 2
    assert "selectedId" not in json.dumps(g.public())
    g.act("b", Action(action="reopen"), 2)
    _choose(g, "b", wrong, 2)
    assert g.attempts == 1 and not g.ready and not g.selected
    assert wrong not in {o["id"] for o in g.options}
    with pytest.raises(Invalid):
        _choose(g, "a", wrong)
    wrong2 = next(o["id"] for o in g.options if o["id"] != g.card.id)
    for p in g.players:
        _choose(g, p, wrong2, 3)
    assert g.stage == "reveal" and g.score == 0 and g.attempts == 0
    with pytest.raises(Invalid, match="STALE_PHASE"):
        g.act("a", Action(action="confirm"), 4)


@pytest.mark.parametrize("pace,limit", [(0, 90), (1, 60), (2, 45)], ids=["calm", "normal", "fast"])
def test_timeout_and_validation(pace: int, limit: int) -> None:
    """Точная граница времени и некорректные действия не дают очков."""
    g = Clues(["a", "b"], Settings(pace=pace), 1)
    assert g.deadline == limit
    for p, action in [
        ("stranger", Action(action="confirm")),
        ("a", Action(action="confirm")),
        ("a", Action(action="select_option", optionId="bad")),
    ]:
        with pytest.raises(Invalid):
            g.act(p, action, 1)
    with pytest.raises(Invalid, match="STALE_PHASE"):
        _choose(g, "a", g.card.id, limit)
    g.advance(limit)
    assert g.stage == "reveal" and g.score == 0 and g.public()["clues"]


def test_disconnect_pause_reconnect_and_recent() -> None:
    """Пауза замораживает отключение, подсказки сохраняются, недавние исключаются."""
    r = Room(Settings())
    ids = [r.join(str(i), i, 0) for i in range(3)]
    for p in ids:
        r.presence(p, True, 0)
    host, guest, spectator = ids
    r.command(host, False, Action(action="vote_game", value="clues"), 0)
    r.command(host, False, Action(action="select_game"), 0)
    for p in ids[:2]:
        r.command(p, False, Action(action="set_participation", value="ready"), 0)
    r.command(host, False, Action(action="start_round", confirmed=True), 0)
    r.advance(3)
    g = r.game
    assert isinstance(g, Clues)
    recent = {c.id for c in g.cards}
    assert not r.snapshot(spectator, False, 3)["private"]
    assert not r.snapshot("", False, 3)["private"]
    before = g.private(guest)
    r.presence(guest, False, 4)
    assert r.phase == "PLAYING"
    r.advance(19)
    assert len(g.private(host)["myClues"]) == 2
    r.command(host, False, Action(action="pause"), 19)
    r.advance(100)
    assert g.stage == "active" and len(g.private(host)["myClues"]) == 2
    r.command(host, False, Action(action="resume"), 100)
    r.advance(103)
    r.advance(103.1)
    assert len(g.private(host)["myClues"]) == 4
    assert not g.private(guest)["allowedActions"]
    r.presence(guest, True, 104)
    r.advance(104)
    assert g.private(guest)["allowedActions"]
    assert set(before["myClues"]) <= set(g.private(host)["myClues"])
    # Returned players vote again; assigned clues stay with their new owner until next item.
    _choose(g, host, g.card.id, 18)
    assert g.stage == "active"
    _choose(g, guest, g.card.id, 18)
    assert g.stage == "reveal"
    r.command(host, False, Action(action="abort_round", confirmed=True), 105)
    r.command(host, False, Action(action="retry_game"), 106)
    for p in ids[:2]:
        r.command(p, False, Action(action="set_participation", value="ready"), 106)
    r.command(host, False, Action(action="start_round", confirmed=True), 106)
    assert isinstance(r.game, Clues)
    assert not recent & {c.id for c in r.game.cards}


def test_short_reconnect_and_absent_vote() -> None:
    """Короткий разрыв сохраняет выбор; долгий не блокирует общее решение."""
    g = Clues(["a", "b", "c"], Settings(), 1)
    _choose(g, "c", g.card.id)
    before = g.private("c")
    g.availability({"a", "b"}, 2)
    g.advance(10)
    g.availability({"a", "b", "c"}, 11)
    assert g.private("c") == before
    g.availability({"a", "b"}, 12)
    g.advance(27.1)
    assert not g.private("c")["myClues"]
    for p in ["a", "b"]:
        _choose(g, p, g.card.id, 28)
    assert g.stage == "reveal" and g.score == 1


def test_protocol_duplicate_and_stale(tmp_path: Path) -> None:
    """Повтор actionId не повторяет ход, старая ревизия и чужая роль отклоняются."""
    from ipaddress import IPv4Address

    from fastapi.testclient import TestClient

    from backend.config import Config
    from backend.main import create_app

    app = create_app(
        Config(db_path=tmp_path / "clues.sqlite", lan_ip=IPv4Address("127.0.0.1")), lambda: 3.0
    )
    with TestClient(app) as client:
        code = client.get("/api/bootstrap").json()["code"]
        auth = client.post(
            f"/api/rooms/{code}/join",
            json={"name": "Друг", "avatar": 0},
            headers={"origin": "http://127.0.0.1:8000"},
        ).json()
        r = app.state.room
        pid = next(iter(r.players))
        guest = r.join("Гость", 1, 0)
        r.presence(guest, True, 0)
        with client.websocket_connect("/ws", headers={"origin": "http://127.0.0.1:8000"}) as ws:
            ws.send_json(
                {
                    "type": "hello",
                    "role": "player",
                    "roomCode": code,
                    "sessionToken": auth["sessionToken"],
                }
            )
            ws.receive_json()
            r.game_id = "clues"
            r.game = Clues([pid, guest], Settings(), 1)
            r.players[pid].status = r.players[guest].status = "active"
            r.phase = "PLAYING"
            r.round_id = "clues-round"
            snap = r.snapshot(pid, False, 3)
            envelope = {k: snap[k] for k in ("v", "roomId", "phaseId", "roundId", "lobbyRevision")}
            envelope.update(
                type="action",
                actionId="pick",
                action="select_option",
                payload={"optionId": r.game.card.id},
            )
            ws.send_json(envelope)
            ack = ws.receive_json()
            assert ack["code"] == "OK"
            latest = ws.receive_json()
            ws.send_json(envelope)
            assert ws.receive_json() == ack
            assert r.rev == latest["revision"]
            for change in ({"phaseId": "old"}, {"lobbyRevision": -1}, {"roundId": "old"}):
                ws.send_json(dict(envelope, actionId=str(change), **change))
                assert ws.receive_json()["code"] == "STALE_PHASE"
            ws.send_json(dict(envelope, actionId="wrong", payload={"optionId": "missing"}))
            assert ws.receive_json()["code"] == "INVALID_OPTION"
