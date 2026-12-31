import json
from collections import Counter
from pathlib import Path
from random import Random

import pytest

from backend.games.base import Action, Invalid, Settings
from backend.games.quiz import CARDS, Quiz, compatible, make_packs
from backend.room import Room


def _answer(game: Quiz, p: str, option: str | None = None, t: float = 1) -> None:
    game.act(
        p,
        Action(
            action="select_answer",
            questionId=game.card["id"],
            optionId=str(game.card["correct"]) if option is None else option,
        ),
        t,
    )


def _room(n: int, room: Room | None = None) -> tuple[Room, list[str]]:
    room = room or Room(Settings())
    players = [room.join(str(i), i, 0) for i in range(n)]
    for p in players:
        room.presence(p, True, 0)
    room.command(players[0], False, Action(action="vote_game", value="quiz"), 0)
    room.command(players[0], False, Action(action="select_game"), 0)
    for p in players:
        room.command(p, False, Action(action="set_participation", value="ready"), 0)
    return room, players


def test_content_and_cycles() -> None:
    """Весь пул используется ровно один раз; все партии независимы от подсказок."""
    assert len(CARDS) == 120
    assert Counter(c["topic"] for c in CARDS) == {"potter": 60, "newyear": 60}
    assert len({c["id"] for c in CARDS}) == len({c["question"] for c in CARDS}) == 120
    for card in CARDS:
        assert len(card["options"]) == len(set(card["options"])) == 4
        assert type(card["correct"]) is int and 0 <= card["correct"] < 4
        assert card["difficulty"] == "easy" and card["verified"] is True
        assert card["explanation"]
    for seed in range(500):
        packs = make_packs(Random(seed))
        assert len({c["id"] for pack in packs for c in pack}) == 120
        for pack in packs:
            assert len(pack) == 15
            assert all(c["topic"] == "potter" for c in pack[:5])
            assert all(c["topic"] == "newyear" for c in pack[5:10])
            assert {c["topic"] for c in pack[10:]} == {"potter", "newyear"}
            for i, card in enumerate(pack):
                assert compatible(pack[:i], card)


@pytest.mark.parametrize("n", [2, 3, 4], ids=["two", "three", "four"])
def test_teams_and_full_game(n: int) -> None:
    """Команды набирают по двадцать очков; финал удваивает только верные ответы."""
    room, players = _room(n)
    if n == 4:
        with pytest.raises(Invalid, match="NEED_TEAMS"):
            room.command(players[0], False, Action(action="start_round"), 0)
        with pytest.raises(Invalid):
            room.command(players[1], False, Action(action="shuffle_teams"), 0)
        for i, p in enumerate(players):
            room.command(
                p, False, Action(action="join_team", value="owls" if i < 2 else "snowmen"), 0
            )
        room.command(players[0], False, Action(action="shuffle_teams"), 0)
    room.command(players[0], False, Action(action="start_round"), 0)
    room.advance(3)
    game = room.game
    assert isinstance(game, Quiz)
    assert sorted(Counter(game.teams.values()).values()) == ([2, 2] if n == 4 else [n])
    for number in range(1, 16):
        assert game.number == number
        t = game.deadline - 1
        for p in players:
            _answer(game, p, t=t)
        assert game.stage == "reveal"
        assert set(game.scores.values()) == {number if number <= 10 else 10 + (number - 10) * 2}
        game.advance(game.deadline)
    assert game.done and set(game.result()["scores"].values()) == {20}
    if n == 4:
        assert game.result()["title"] == "Победила дружба"


def test_disagreement_privacy_and_lock() -> None:
    """Несогласие не фиксируется, соперники не видят выбор; согласие нельзя отменить."""
    game = Quiz(["a", "b", "c", "d"], Settings(), 1)
    _answer(game, "a", "0")
    _answer(game, "b", "1")
    assert game.answers == {}
    assert game.private("b")["partnerSelectedId"] == "0"
    assert game.private("c")["partnerSelections"] == {"d": None}
    for view in (game.public(), game.private("a"), game.private("c")):
        assert not {"correct", "explanation", "teamAnswers"} & view.keys()
    _answer(game, "a", "1")
    assert game.answers == {"owls": "1"}
    assert game.private("a")["allowedActions"] == []
    with pytest.raises(Invalid):
        _answer(game, "a", "2")
    game.advance(45)
    assert game.public()["teamAnswers"] == {"owls": "1"}
    assert game.public()["correct"] == game.card["correct"]
    assert game.scores["snowmen"] == 0


@pytest.mark.parametrize("pace,limit", [(0, 45), (1, 30), (2, 20)], ids=["calm", "normal", "fast"])
def test_timeout_and_validation(pace: int, limit: int) -> None:
    """Просроченные, чужие и неверные варианты не меняют счёт."""
    game = Quiz(["a", "b"], Settings(pace=pace), 2)
    with pytest.raises(Invalid, match="STALE_TASK"):
        game.act("a", Action(action="select_answer", questionId="old", optionId="0"), 1)
    with pytest.raises(Invalid):
        _answer(game, "stranger")
    with pytest.raises(Invalid):
        _answer(game, "a", "4")
    _answer(game, "a", "0")
    _answer(game, "b", "1")
    game.advance(limit - 0.001)
    assert game.stage == "active"
    game.advance(limit)
    assert game.stage == "reveal" and game.score == 0
    assert game.public()["teamAnswers"] == {}
    with pytest.raises(Invalid):
        _answer(game, "b", "0", limit)
    game.advance(15 * (limit + 7))
    assert game.done and game.score == 0


def test_pause_reconnect_and_absence() -> None:
    """Пауза не расходует 15 секунд, краткий reconnect сохраняет выбор и роль."""
    room, players = _room(3)
    room.command(players[0], False, Action(action="start_round"), 0)
    room.advance(3)
    game = room.game
    assert isinstance(game, Quiz)
    _answer(game, players[0], t=1)
    _answer(game, players[1], t=1)
    room.presence(players[2], False, 4)
    room.command(players[0], False, Action(action="pause"), 9)
    room.advance(100)
    assert game.stage == "active"
    with pytest.raises(Invalid, match="PAUSED"):
        room.command(players[0], False, Action(action="select_answer"), 100)
    room.command(players[0], False, Action(action="resume"), 100)
    room.advance(103)
    room.advance(113)
    assert game.stage == "active"
    room.presence(players[2], True, 113)
    assert game.private(players[0])["selectedId"] == str(game.card["correct"])
    room.presence(players[2], False, 114)
    room.advance(129)
    assert game.stage == "active"
    room.advance(129.001)
    assert game.stage == "reveal" and game.score == 1
    assert room.snapshot("", False, 129.001)["private"] == {}
    room.presence(players[2], True, 130)
    assert game.private(players[2])["team"] == "owls"


def test_all_offline_no_answer() -> None:
    """Отсутствующая целиком команда не получает автоматического ответа."""
    game = Quiz(["a", "b"], Settings(), 3)
    _answer(game, "a")
    game.availability(set(), 2)
    game.advance(18)
    assert game.answers == {} and game.stage == "active"


def test_room_cycles_and_random(monkeypatch: pytest.MonkeyPatch) -> None:
    """Повтор партии продолжает пул, случайное меню включает квиз."""
    room, players = _room(2)
    seen: set[str] = set()
    for _ in range(8):
        room.command(players[0], False, Action(action="start_round"), 0)
        assert isinstance(room.game, Quiz)
        ids = {c["id"] for c in room.game.cards}
        assert not seen & ids
        seen |= ids
        room.command(players[0], False, Action(action="abort_round", confirmed=True), 0)
        room.command(players[0], False, Action(action="retry_game"), 0)
        for p in players:
            room.command(p, False, Action(action="set_participation", value="ready"), 0)
    assert len(seen) == 120
    room.command(players[0], False, Action(action="start_round"), 0)
    assert isinstance(room.game, Quiz)
    assert len(room.game.cards) == 15
    room.command(players[0], False, Action(action="return_lobby", confirmed=True), 0)
    room.history.clear()

    def choose(options: list[str]) -> str:
        assert "quiz" in options
        return "quiz"

    monkeypatch.setattr("backend.room.secrets.choice", choose)
    room.command(players[0], False, Action(action="random_game"), 0)
    assert room.game_id == "quiz"


def test_protocol_quiz(tmp_path: Path) -> None:
    """Сервер отклоняет старую ревизию, подмену игрока и повтор actionId."""
    from ipaddress import IPv4Address

    from fastapi.testclient import TestClient

    from backend.config import Config
    from backend.main import create_app

    now = [0.0]
    app = create_app(
        Config(db_path=tmp_path / "quiz.db", lan_ip=IPv4Address("127.0.0.1")), clock=lambda: now[0]
    )
    with TestClient(app) as client:
        actual, players = _room(2, app.state.room)
        actual.command(players[0], False, Action(action="start_round"), 0)
        now[0] = 3
        actual.advance(3)
        with client.websocket_connect("/ws", headers={"origin": "http://127.0.0.1:8000"}) as ws:
            ws.send_json(
                {
                    "type": "hello",
                    "role": "player",
                    "roomCode": actual.code,
                    "sessionToken": actual.players[players[0]].token,
                }
            )
            snapshot = ws.receive_json()
            game = actual.game
            assert isinstance(game, Quiz)
            env = {k: snapshot[k] for k in ("v", "roomId", "roundId", "phaseId", "lobbyRevision")}
            env.update(
                type="action",
                action="select_answer",
                actionId="answer",
                payload={"questionId": game.card["id"], "optionId": "0"},
            )

            def ack(message: dict[str, object]) -> str:
                ws.send_json(message)
                while True:
                    response = ws.receive_json()
                    if response["type"] == "ack":
                        return str(response["code"])

            assert ack(dict(env, actionId="old", lobbyRevision=-1)) == "STALE_PHASE"
            assert (
                ack(dict(env, actionId="foreign", payload={"questionId": "old", "optionId": "0"}))
                == "STALE_TASK"
            )
            assert (
                ack(
                    dict(
                        env,
                        actionId="spoof",
                        payload={
                            "questionId": game.card["id"],
                            "optionId": "0",
                            "playerId": players[1],
                        },
                    )
                )
                == "INVALID"
            )
            assert ack(env) == "OK"
            revision = actual.rev
            assert ack(env) == "OK" and actual.rev == revision
            assert game.selected == {players[0]: "0"}
            assert "explanation" not in json.dumps(game.public())
            now[0] = 48
            assert ack(dict(env, actionId="late")) == "STALE_PHASE"
        assert client.get("/assets/quiz.json").status_code == 404


def test_wrong_answer_and_solo_team() -> None:
    """Ошибка не штрафует, оставшийся участник отвечает только за свою команду."""
    game = Quiz(["a", "b", "c", "d"], Settings(), 4)
    wrong = str((game.card["correct"] + 1) % 4)
    _answer(game, "a", wrong)
    _answer(game, "b", wrong)
    _answer(game, "c")
    game.availability({"a", "b", "c"}, 2)
    game.advance(17)
    assert game.stage == "active"
    game.advance(17.001)
    assert game.stage == "reveal"
    assert game.scores == {"owls": 0, "snowmen": 1}
    game.advance(game.deadline)
    assert game.public()["teamReady"] == {"owls": False, "snowmen": False}
    assert game.selected == {}
    assert "correct" not in game.public()
