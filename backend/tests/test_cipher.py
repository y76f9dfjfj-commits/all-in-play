import json
from collections import Counter
from pathlib import Path
from random import Random

import pytest

from backend.games.base import Action, Invalid, Settings
from backend.games.cipher import Cipher
from backend.games.cipher_puzzles import generate
from backend.room import Room


def _rotations(points: list[list[int]]) -> list[list[list[int]]]:
    result = []
    for _ in range(4):
        points = [[-y, x] for x, y in points]
        x0, y0 = min(p[0] for p in points), min(p[1] for p in points)
        points = sorted([[x - x0, y - y0] for x, y in points])
        result.append(points)
    return result


@pytest.mark.parametrize("kind", ["sequence", "maze", "shape", "pattern"], ids=str)
@pytest.mark.parametrize("level", range(3), ids=["easy", "normal", "hard"])
def test_generators(kind: str, level: int) -> None:
    """Независимо решает 500 задач каждого типа и уровня, проверяя единственность."""
    for seed in range(500):
        puzzle, answer = generate(kind, level, Random(seed))
        assert (puzzle, answer) == generate(kind, level, Random(seed))
        data, options = puzzle["data"], puzzle["options"]
        assert len(options) == len({o["id"] for o in options}) == 4
        assert len({json.dumps(o["drawing"]) for o in options}) == 4
        if kind == "maze":
            size = data["size"]
            assert size == [4, 5, 7][level]
            reachable = {0}
            for a, b in data["edges"]:
                assert 0 <= a < size * size and 0 <= b < size * size
                assert abs(a // size - b // size) + abs(a % size - b % size) == 1
            while True:
                expanded = reachable | {
                    b for a, b in data["edges"] for a, b in ((a, b), (b, a)) if a in reachable
                }
                if expanded == reachable:
                    break
                reachable = expanded
            winners = [o["id"] for o in options if data["exits"][o["drawing"]] in reachable]
        elif kind == "shape":
            assert len(data["shape"]) == 4 + level
            rotations = _rotations(data["shape"])
            winners = [o["id"] for o in options if o["drawing"] in rotations]
            assert next(o["drawing"] for o in options if o["id"] == answer) != data["shape"]
        else:
            if kind == "sequence":
                row = data["row"]
                period = 2 if level == 0 else 3
                expected = [row[-period][0], row[-2][1], 0]
                assert all(item[0] == row[i % period][0] for i, item in enumerate(row))
            else:
                grid = data["grid"]
                expected = [(grid[7][0] + 1) % 4, grid[7][1], grid[5][2]]
            winners = [o["id"] for o in options if o["drawing"] == expected]
        assert winners == [answer], (kind, level, seed)


def _solve(game: Cipher, player: str, t: float = 1) -> None:
    while game.private(player)["cellsLeft"] and game.stage == "active":
        cell = next(c for c in game.cells if c["owner"] == player and not c["opened"])
        game.act(
            player,
            Action(action="submit_answer", puzzleId=cell["puzzle"]["id"], optionId=cell["answer"]),
            t,
        )


@pytest.mark.parametrize("n", [2, 3, 4], ids=["two", "three", "four"])
def test_full_round(n: int) -> None:
    """Распределение справедливо, четыре типа уникальны, три замка открываются сами."""
    players = [str(i) for i in range(n)]
    game = Cipher(players, Settings(), 42)
    doubles: list[str] = []
    for lock in range(3):
        assert game.number == lock + 1
        counts = Counter(c["owner"] for c in game.cells)
        assert sorted(counts.values()) == {2: [2, 2], 3: [1, 1, 2], 4: [1, 1, 1, 1]}[n]
        doubles.extend(p for p, count in counts.items() if count == 2)
        assert len({c["kind"] for c in game.cells}) == 4
        for p in players:
            _solve(game, p, lock * 4 + 1)
        assert game.stage == "reveal" and game.score == lock + 1
        assert all(s is not None for s in game.public()["openedSymbols"])
        game.advance(game.deadline - 0.001)
        assert game.stage == "reveal"
        game.advance(game.deadline)
    assert game.done and game.result()["score"] == 3
    if n == 3:
        assert set(doubles) == set(players)


def test_hints_and_retry() -> None:
    """Помощь доступна готовым и относится только к видимым задачам; ошибки без штрафа."""
    game = Cipher(["a", "b"], Settings(), 10)
    with pytest.raises(Invalid):
        game.act("a", Action(action="send_hint"), 0)
    _solve(game, "a")
    first = game.private("b")["puzzle"]
    for _ in range(2):
        game.act("a", Action(action="send_hint"), 1)
    assert len(game.private("b")["disabledOptions"]) == 2
    assert "send_hint" not in game.private("a")["allowedActions"]
    with pytest.raises(Invalid, match="NO_HINT"):
        game.act("a", Action(action="send_hint"), 1)
    cell = next(c for c in game.cells if c["puzzle"]["id"] == first["id"])
    assert cell["answer"] not in cell["disabled"]
    wrong = next(
        o["id"]
        for o in first["options"]
        if o["id"] != cell["answer"] and o["id"] not in cell["disabled"]
    )
    game.act("b", Action(action="submit_answer", puzzleId=first["id"], optionId=wrong), 2)
    assert game.private("b")["allowedActions"] == []
    game.advance(4.999)
    assert game.private("b")["puzzle"]["id"] == first["id"]
    game.advance(5)
    current = game.private("b")
    assert current["puzzle"]["id"] != first["id"]
    assert current["puzzle"]["type"] == first["type"]
    assert current["disabledOptions"] == [] and game.score == 0
    with pytest.raises(Invalid, match="STALE_TASK"):
        game.act("b", Action(action="submit_answer", puzzleId=first["id"], optionId=wrong), 5)
    with pytest.raises(Invalid):
        game.act("stranger", Action(action="send_hint"), 5)


@pytest.mark.parametrize("pace,limit", [(0, 90), (1, 70), (2, 50)], ids=str)
def test_timeout_and_projection(pace: int, limit: int) -> None:
    """Закрытый замок не приносит штрафа и не раскрывает секреты ни одному экрану."""
    game = Cipher(["a", "b"], Settings(pace=pace), 42)
    public = game.public()
    assert public["openedSymbols"] == [None] * 4
    for view in [public, game.private("a"), game.private("b")]:
        assert not {"answer", "seed", "symbol", "correct"} & set(json.loads(json.dumps(view)))
        assert '"answer"' not in json.dumps(view) and '"seed"' not in json.dumps(view)
    assert "puzzle" not in public
    a = game.private("a")["puzzle"]
    with pytest.raises(Invalid, match="STALE_TASK"):
        game.act("b", Action(action="submit_answer", puzzleId=a["id"], optionId="0"), 0)
    game.advance(limit - 0.001)
    assert game.stage == "active"
    game.advance(limit)
    assert game.stage == "reveal" and not game.public()["success"]
    game.advance(limit + 3)
    assert game.number == 2 and game.score == 0
    game.advance(3 * (limit + 3))
    assert game.done and game.result()["score"] == 0


def test_presence_pause_reconnect_transfer() -> None:
    """Ровно 15 активных секунд отсчитываются от disconnect, reconnect отменяет передачу."""
    room = Room(Settings())
    players = [room.join(str(i), i, 0) for i in range(3)]
    for p in players:
        room.presence(p, True, 0)
    room.command(players[0], False, Action(action="vote_game", value="cipher"), 0)
    room.command(players[0], False, Action(action="select_game"), 0)
    for p in players:
        room.command(p, False, Action(action="set_participation", value="ready"), 0)
    room.command(players[0], False, Action(action="start_round"), 0)
    room.advance(3)
    game = room.game
    assert isinstance(game, Cipher)
    original = game.private(players[1])
    room.presence(players[1], False, 4)
    room.advance(18.9)
    room.presence(players[1], True, 18.9)
    room.advance(19)
    assert game.private(players[1]) == original
    room.presence(players[1], False, 20)
    room.command(players[0], False, Action(action="pause"), 25)
    room.advance(100)
    assert game.private(players[1]) == original
    with pytest.raises(Invalid, match="PAUSED"):
        room.command(players[0], False, Action(action="send_hint"), 100)
    room.command(players[0], False, Action(action="resume"), 100)
    room.advance(103)
    room.advance(112.999)
    assert game.private(players[1])["cellsLeft"] == 1
    room.advance(113)
    assert game.private(players[1])["cellsLeft"] == 0
    assert sum(game.private(p)["cellsLeft"] for p in players) == 4
    room.presence(players[1], True, 114)
    assert game.private(players[1])["cellsLeft"] == 0
    assert room.snapshot("", False, 114)["private"] == {}


def test_protocol_cipher(tmp_path: Path) -> None:
    """WS отклоняет чужую задачу, старую ревизию и повторно не засчитывает actionId."""
    from ipaddress import IPv4Address

    from fastapi.testclient import TestClient

    from backend.config import Config
    from backend.main import create_app

    now = [0.0]
    app = create_app(
        Config(db_path=tmp_path / "cipher.db", lan_ip=IPv4Address("127.0.0.1")),
        clock=lambda: now[0],
    )
    headers = {"origin": "http://127.0.0.1:8000"}
    with TestClient(app) as client:
        room = app.state.room
        ids = [room.join(str(i), i, 0) for i in range(2)]
        for p in ids:
            room.presence(p, True, 0)
        room.command(ids[0], False, Action(action="vote_game", value="cipher"), 0)
        room.command(ids[0], False, Action(action="select_game"), 0)
        for p in ids:
            room.command(p, False, Action(action="set_participation", value="ready"), 0)
        room.command(ids[0], False, Action(action="start_round"), 0)
        now[0] = 3
        room.advance(3)
        with client.websocket_connect("/ws", headers=headers) as ws:
            ws.send_json(
                {
                    "type": "hello",
                    "role": "player",
                    "roomCode": room.code,
                    "sessionToken": room.players[ids[0]].token,
                }
            )
            snapshot = ws.receive_json()
            game = room.game
            cell = game.cells[0]
            env = {k: snapshot[k] for k in ("v", "roomId", "roundId", "phaseId", "lobbyRevision")}
            env.update(
                type="action",
                action="submit_answer",
                actionId="answer",
                payload={"puzzleId": cell["puzzle"]["id"], "optionId": cell["answer"]},
            )

            def ack(message: dict[str, object]) -> str:
                ws.send_json(message)
                while True:
                    response = ws.receive_json()
                    if response["type"] == "ack":
                        return str(response["code"])

            assert ack(dict(env, actionId="old", lobbyRevision=-1)) == "STALE_PHASE"
            assert (
                ack(
                    dict(
                        env,
                        actionId="foreign",
                        payload={"puzzleId": game.cells[1]["puzzle"]["id"], "optionId": "0"},
                    )
                )
                == "STALE_TASK"
            )
            assert (
                ack(dict(env, actionId="spoof", payload=dict(env["payload"], playerId=ids[1])))
                == "INVALID"
            )
            assert ack(env) == "OK"
            revision = room.rev
            assert ack(env) == "OK" and room.rev == revision
            assert sum(c["opened"] for c in game.cells) == 1
            now[0] = 93
            assert ack(dict(env, actionId="late")) == "STALE_PHASE"
            assert game.score == 0


def test_random_menu(monkeypatch: pytest.MonkeyPatch) -> None:
    """Случайный выбор включает девятую игру без особого клиентского списка."""

    def choose(options: list[str]) -> str:
        assert len(options) == 9 and "cipher" in options
        return "cipher"

    room = Room(Settings())
    pid = room.join("Игрок", 0, 0)
    room.presence(pid, True, 0)
    monkeypatch.setattr("backend.room.secrets.choice", choose)
    room.command(pid, False, Action(action="random_game"), 0)
    assert room.game_id == "cipher" and room.phase == "RULES"


def test_all_offline_and_transfer() -> None:
    """Без подключённых ячейки сохраняются, после возврата передаются без потери прогресса."""
    game = Cipher(["a", "b"], Settings(), 1)
    cell = game.cells[0]
    game.act(
        "a",
        Action(action="submit_answer", puzzleId=cell["puzzle"]["id"], optionId=cell["answer"]),
        1,
    )
    game.availability(set(), 2)
    game.advance(17)
    assert game.private("a")["cellsLeft"] == 1
    assert game.private("b")["cellsLeft"] == 2
    game.availability({"b"}, 18)
    game.advance(18)
    assert game.private("a")["cellsLeft"] == 0
    assert game.private("b")["cellsLeft"] == 3
    assert game.public()["openedSymbols"][0] == cell["symbol"]
    _solve(game, "b", 19)
    assert game.score == 1
