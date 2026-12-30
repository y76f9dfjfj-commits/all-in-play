import sqlite3
from contextlib import closing
from ipaddress import IPv4Address
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Config
from backend.games.base import Action, Invalid, Settings
from backend.main import create_app
from backend.room import Room
from backend.storage import Storage


def setup_room() -> tuple[Room, list[str]]:
    """Начинает игру двух из четырёх подключённых телефонов."""
    r = Room(Settings())
    ids = [r.join("Друзья" + str(i), i, 0) for i in range(4)]
    for p in ids:
        r.presence(p, True, 0)
    r.command(ids[0], False, Action(action="vote_game", value="sync"), 0)
    r.command(ids[0], False, Action(action="select_game"), 0)
    for p in ids[:2]:
        r.command(p, False, Action(action="set_participation", value="ready"), 0)
    with pytest.raises(Invalid, match="CONFIRM"):
        r.command(r.host, False, Action(action="start_round"), 0)
    r.command(r.host, False, Action(action="start_round", confirmed=True), 0)
    r.advance(3)
    return r, ids


def test_roster() -> None:
    """Четыре телефона занимают все места. Зрители не получают карточки."""
    r, ids = setup_room()
    with pytest.raises(Invalid, match="ROOM_FULL"):
        r.join("Ещё", 4, 3)
    for p in [*ids[2:], ""]:
        snapshot = r.snapshot(p, False, 3)
        assert not snapshot["private"] and "options" not in str(snapshot["public"])
        with pytest.raises(Invalid):
            r.command(p, False, Action(action="confirm"), 4)
    for p in ids[:2]:
        assert len(r.snapshot(p, False, 3)["private"]["options"]) == 4
    with pytest.raises(Invalid):
        r.command(ids[1], False, Action(action="pause"), 5)
    r.command("", True, Action(action="pause"), 6)
    assert r.phase == "PAUSED"


def test_disconnect() -> None:
    """Пауза сохраняет выбор, передача прав через 15 секунд не откатывается."""
    r, ids = setup_room()
    a, b = ids[:2]
    selected = r.snapshot(a, False, 3)["private"]["options"][0]
    r.command(a, False, Action(action="select_option", value=selected), 7)
    r.presence(a, False, 8)
    r.advance(22.9)
    assert r.phase == "PAUSED" and r.host == a
    r.advance(23)
    assert r.host == b
    with pytest.raises(Invalid, match="WAIT"):
        r.command(b, False, Action(action="resume"), 24)
    r.presence(a, True, 35)
    r.command(b, False, Action(action="resume"), 36)
    r.advance(39)
    assert r.phase == "PLAYING" and r.host == b
    assert r.snapshot(a, False, 39)["private"]["selected"] == selected
    r.advance(58.999)
    assert r.game and r.game.stage == "active"
    r.advance(59)
    assert r.game.stage == "reveal" and r.game.score == 0
    with pytest.raises(Invalid):
        r.command(a, False, Action(action="confirm"), 59)
    r.command(b, False, Action(action="abort_round", confirmed=True), 60)
    assert all(p.status == "undecided" for p in r.players.values())
    r.command(b, False, Action(action="retry_game"), 61)
    assert r.game is None and r.phase == "RULES"
    with pytest.raises(Invalid):
        r.command(b, False, Action(action="start_round"), 62)


def test_database(tmp_path: Path) -> None:
    """Реальная SQLite сохраняет результат один раз, настройки переживают перезапуск."""
    db = Storage(tmp_path / "play.sqlite", "first")
    db.open()
    db.save("settings", Settings(winter=True).model_dump())
    r, ids = setup_room()
    r.advance(999)
    assert r.phase == "RESULTS"
    kind, d = r.pending.pop()
    assert ids[0] not in str(d) and r.players[ids[0]].name not in str(d)
    db.save(kind, d)
    db.save(kind, d)
    with closing(sqlite3.connect(db.path)) as conn:
        assert conn.execute("select count(*) from game_results").fetchone() == (1,)
    db.save("clear", {})
    with closing(sqlite3.connect(db.path)) as conn:
        assert conn.execute("select count(*) from game_results").fetchone() == (0,)
    assert Storage(db.path, "second").open().winter


def test_protocol(tmp_path: Path) -> None:
    """Проверяет повтор actionId и смену фаз на отдельном WebSocket."""
    app = create_app(Config(db_path=tmp_path / "t.db", lan_ip=IPv4Address("127.0.0.1")))
    headers = {"origin": "http://127.0.0.1:8000"}
    with TestClient(app) as c:
        config = c.get("/api/bootstrap").json()
        code = config["code"]
        url = "/api/rooms/" + code + "/join"
        assert c.post(url, json={"name": "Фокс", "avatar": 1}).status_code == 400
        assert c.post(url, headers=headers, json={"name": "<b>", "avatar": 1}).status_code == 422
        assert c.post("/api/rooms/" + code + "/host-claim", headers=headers).status_code == 400
        auth = c.post(url, headers=headers, json={"name": "Лис", "avatar": 1}).json()
        with c.websocket_connect("/ws", headers=headers) as ws:
            ws.send_json(
                {
                    "type": "hello",
                    "role": "player",
                    "roomCode": code,
                    "sessionToken": auth["sessionToken"],
                }
            )
            snap = ws.receive_json()
            assert snap["me"] == snap["public"]["host"]
            env = {k: snap[k] for k in ("v", "roomId", "phaseId", "roundId", "lobbyRevision")}
            env.update(type="action", action="vote_game", actionId="one", payload={"value": "sync"})
            ws.send_json(env)
            ack = ws.receive_json()
            assert ack["code"] == "OK"
            nxt = ws.receive_json()
            ws.send_json(env)
            assert ws.receive_json() == ack
            assert app.state.room.rev == nxt["revision"]
            ws.send_json(dict(env, actionId="two", phaseId="old"))
            assert ws.receive_json()["code"] == "STALE_PHASE"
            ws.send_json(dict(env, actionId="three", payload={"playerId": snap["me"]}))
            assert ws.receive_json()["code"] == "INVALID"
