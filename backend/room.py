import secrets
from dataclasses import dataclass
from random import Random
from time import time
from uuid import uuid4

from .games.base import Action, GameSession, Invalid, Settings, View, require
from .games.cipher import Cipher
from .games.clues import Clues
from .games.quiz import Quiz, make_packs
from .games.registry import GAMES
from .games.witnesses import Witnesses


@dataclass
class Player:
    """Сетевое присутствие независимо от участия в раунде."""

    name: str
    avatar: int
    token: str
    offline: float | None
    status: str = "undecided"
    vote: str = ""


class Room:
    """Одна комната с последовательной обработкой событий."""

    def __init__(self, settings: Settings):
        self.id = uuid4().hex
        self.code = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(4))
        self.players: dict[str, Player] = {}
        self.host = ""
        self.phase = "LOBBY"
        self.game_id = ""
        self.game: GameSession | None = None
        self.settings = settings
        self.round_id = ""
        self.rev = 0
        self.epoch = 0
        self.start = 0.0
        self.elapsed = 0.0
        self.pause_reason = ""
        self.requested = False
        self.last_tv: float | None = None
        self.history: list[str] = []
        self.recent_clues: list[str] = []
        self.quiz_packs: list[list[View]] = []
        self.quiz_teams: dict[str, str] = {}
        self.achievements = 0
        self.rotations = dict.fromkeys(GAMES, 0)
        self.pending: list[tuple[str, View]] = []
        self.aborted = False

    def join(self, name: str, avatar: int, t: float) -> str:
        """Резервирует свободное место до первого hello."""
        require(len(self.players) < 4, "ROOM_FULL")
        require(all(p.avatar != avatar for p in self.players.values()), "TAKEN")
        pid = uuid4().hex
        self.players[pid] = Player(name, avatar, secrets.token_urlsafe(32), t)
        if self.phase in ("PLAYING", "COUNTDOWN", "PAUSED"):
            self.players[pid].status = "spectating"
        if not self.host:
            self.host = pid
        self.rev += 1
        return pid

    def _phase(self, name: str) -> None:
        self.phase = name
        self.epoch += 1
        self.requested = False

    @property
    def phase_id(self) -> str:
        """Смена подэтапа аннулирует команды с прошлого экрана."""
        return f"{self.epoch}-{self.game.phase if self.game else 0}"

    def _select(self, gid: str) -> None:
        require(gid in GAMES)
        self.quiz_teams = {}
        self.game_id = gid
        self.game = None
        self.round_id = ""
        self.aborted = False
        if not GAMES[gid].competition:
            self.settings.competitive = False
        self.settings.duration = 180
        for p in self.players.values():
            p.status = "undecided"
            p.vote = ""
        self._phase("RULES")

    def _finish(self, t: float, abort: bool = False) -> None:
        assert self.game
        self.aborted = abort
        self.history.append(self.game_id)
        self.rotations[self.game_id] += 1
        if not abort and self.game.target and self.game.score >= self.game.target:
            self.achievements += 1
        result = self.game.result()
        if result["points"]:
            result["points"] = sorted(result["points"].values(), reverse=True)
        self.pending.append(
            (
                "result",
                {
                    "id": self.round_id,
                    "game": self.game_id,
                    "n": self.game.n,
                    "duration": round(
                        self.elapsed if self.phase != "PLAYING" else t - self.start, 2
                    ),
                    "settings": self.settings.model_dump(),
                    "result": result,
                    "aborted": abort,
                },
            )
        )
        self._phase("RESULTS")
        for p in self.players.values():
            p.status = "undecided"

    def _pause(self, t: float, reason: str) -> None:
        self.elapsed = t - self.start
        if isinstance(self.game, Witnesses):
            self.game.pause_observation(self.elapsed)
        self.pause_reason = reason
        self._phase("PAUSED")

    def presence(self, pid: str, online: bool, t: float) -> None:
        """Сохраняет роль и при необходимости замораживает раунд."""
        p = self.players[pid]
        p.offline = None if online else t
        if not self.host and online:
            self.host = pid
        if isinstance(self.game, (Cipher, Clues, Quiz)) and self.phase in (
            "PLAYING",
            "PAUSED",
            "COUNTDOWN",
        ):
            self.game.availability(
                {p for p in self.game.players if self.players[p].offline is None},
                t - self.start if self.phase == "PLAYING" else self.elapsed,
            )
        if not online and p.status == "active" and self.phase == "PLAYING":
            if self.settings.pace == 0 and not isinstance(
                self.game, (Cipher, Clues, Quiz, Witnesses)
            ):
                self._pause(t, "Игрок переподключается")
            else:
                self.requested = True
        self.rev += 1

    def advance(self, t: float) -> None:
        """Продвигает комнату по монотонным часам."""
        for pid, p in list(self.players.items()):
            if p.offline is None:
                continue
            if pid == self.host and t - p.offline >= 15:
                self.host = next((k for k, v in self.players.items() if v.offline is None), "")
                self.rev += 1
            if t - p.offline >= 60 and p.status != "active":
                del self.players[pid]
                self.rev += 1
        if not self.game:
            return
        if self.phase == "COUNTDOWN" and t >= self.start:
            self.start -= self.elapsed
            self._phase("PLAYING")
            self.rev += 1
            if not isinstance(self.game, (Cipher, Clues, Quiz, Witnesses)) and any(
                self.players[k].offline is not None for k in self.game.players
            ):
                self._pause(t, "Ждём подключения")
        if self.phase == "PLAYING":
            before = (self.game.phase, self.game.board.get("change"))
            if isinstance(self.game, (Cipher, Clues, Quiz)):
                self.game.availability(
                    {p for p in self.game.players if self.players[p].offline is None},
                    t - self.start,
                )
            if isinstance(self.game, Witnesses):
                self.game.availability(
                    {
                        p
                        for p in self.game.players
                        if (offline := self.players[p].offline) is None or t - offline < 15
                    },
                    t - self.start,
                )
            self.game.advance(t - self.start)
            if self.game.done:
                self._finish(t)
            elif self.last_tv is not None and t - self.last_tv > 10:
                self._pause(t, "Общий экран отключён")
            elif before == (self.game.phase, self.game.board.get("change")):
                return
            self.rev += 1

    def command(self, pid: str, control: bool, a: Action, t: float) -> None:
        """Проверяет полномочия для каждой операции."""
        cmd = a.action
        player = self.players.get(pid)
        host = bool(pid and pid == self.host)
        admin = host or control
        lobby = self.phase in ("LOBBY", "GAME_SELECTION")
        if cmd == "leave" and player:
            require(player.status != "active")
            del self.players[pid]
            if host:
                self.host = next((k for k, v in self.players.items() if v.offline is None), "")
        elif cmd == "transfer_host" and host:
            require(a.value in self.players and self.players[a.value].offline is None)
            self.host = a.value
        elif cmd == "vote_game" and player and lobby:
            require(a.value in GAMES)
            player.vote = a.value
            self.phase = "GAME_SELECTION"
        elif cmd in ("select_game", "random_game") and host and lobby:
            votes = [p.vote for p in self.players.values() if p.offline is None and p.vote]
            if cmd == "random_game":
                choices = [k for k in GAMES if k not in self.history[-2:]] or list(GAMES)
            else:
                require(votes)
                choices = [k for k in GAMES if votes.count(k) == max(map(votes.count, votes))]
            self._select(secrets.choice(choices))
        elif cmd == "set_participation" and player and self.phase == "RULES":
            require(a.value in ("ready", "skipping"))
            player.status = a.value
        elif cmd == "join_team" and player and self.phase == "RULES" and self.game_id == "quiz":
            require(player.status == "ready" and a.value in ("owls", "snowmen"))
            self.quiz_teams[pid] = a.value
        elif cmd == "shuffle_teams" and host and self.phase == "RULES" and self.game_id == "quiz":
            roster = [
                k for k, v in self.players.items() if v.offline is None and v.status == "ready"
            ]
            require(len(roster) == 4, "NEED_PLAYERS")
            Random(secrets.randbits(64)).shuffle(roster)
            self.quiz_teams = {p: "owls" if i < 2 else "snowmen" for i, p in enumerate(roster)}
        elif cmd == "choose_settings" and host and self.phase == "RULES" and a.settings:
            require(not a.settings.competitive or GAMES[self.game_id].competition)
            require(
                a.settings.duration
                in ([120, 180, 240] if self.game_id == "treasure" else [180, 240, 300])
            )
            self.settings = a.settings
            self.pending.append(("settings", a.settings.model_dump()))
        elif cmd == "start_round" and host and self.phase == "RULES":
            online = {k: v for k, v in self.players.items() if v.offline is None}
            roster = [k for k, v in online.items() if v.status == "ready"]
            require(len(roster) >= 2, "NEED_PLAYERS")
            require(a.confirmed or all(v.status != "undecided" for v in online.values()), "CONFIRM")
            if self.game_id == "quiz" and len(roster) == 4:
                require(
                    all(p in self.quiz_teams for p in roster)
                    and sum(self.quiz_teams.get(p) == "owls" for p in roster) == 2,
                    "NEED_TEAMS",
                )
            for k, v in self.players.items():
                v.status = "active" if k in roster else "spectating"
            self.round_id = uuid4().hex
            self.game = GAMES[self.game_id].game(
                roster,
                self.settings.model_copy(),
                secrets.randbits(64),
                self.rotations[self.game_id],
            )
            if isinstance(self.game, Clues):
                self.game.avoid_recent(self.recent_clues)
                self.recent_clues = (self.recent_clues + [c.id for c in self.game.cards])[-20:]
            if isinstance(self.game, Quiz):
                if not self.quiz_packs:
                    self.quiz_packs = make_packs(Random(secrets.randbits(64)))
                teams = {p: self.quiz_teams[p] if len(roster) == 4 else "owls" for p in roster}
                self.game.configure(self.quiz_packs.pop(0), teams)
            self.start = t + 3
            self.elapsed = 0
            self._phase("COUNTDOWN")
        elif cmd == "request_pause" and player and self.phase == "PLAYING":
            self.requested = True
        elif cmd == "pause" and admin and self.phase == "PLAYING":
            self._pause(t, "Пауза")
        elif cmd == "resume" and admin and self.phase == "PAUSED":
            require(
                isinstance(self.game, (Cipher, Clues, Quiz, Witnesses))
                or all(p.offline is None or p.status != "active" for p in self.players.values()),
                "WAIT",
            )
            self.start = t + 3
            self._phase("COUNTDOWN")
        elif (
            cmd == "abort_round"
            and admin
            and a.confirmed
            and self.phase in ("PAUSED", "COUNTDOWN", "PLAYING")
        ):
            self._finish(t, True)
        elif cmd == "return_lobby" and admin:
            if self.phase in ("PAUSED", "PLAYING", "COUNTDOWN"):
                require(a.confirmed, "CONFIRM")
                self._finish(t, True)
            self.game = None
            self.round_id = self.game_id = ""
            for v in self.players.values():
                v.vote = ""
            self._phase("LOBBY")
        elif cmd == "retry_game" and host and self.phase == "RESULTS":
            self._select(self.game_id)
        elif cmd == "clear_history" and host and a.confirmed and lobby:
            self.history.clear()
            self.achievements = 0
            self.pending.append(("clear", {}))
        elif cmd == "treasure_finish":
            require(
                host
                and a.confirmed
                and self.game_id == "treasure"
                and self.phase == "PLAYING"
                and self.game
                and self.game.stage == "active"
                and self.game.score >= self.game.target
                and not self.settings.competitive,
                "FORBIDDEN",
            )
            self._finish(t)
        elif self.phase == "PLAYING" and self.game and player and player.status == "active":
            self.game.act(pid, a, t - self.start)
        else:
            raise Invalid("PAUSED" if self.phase == "PAUSED" else "FORBIDDEN")
        self.rev += 1

    def snapshot(self, pid: str, control: bool, t: float) -> View:
        """Формирует снимок для одного соединения."""
        now = round(time() * 1000)
        people = [
            {
                "id": k,
                "name": p.name,
                "avatar": p.avatar,
                "online": p.offline is None,
                "status": p.status,
                "vote": p.vote,
            }
            for k, p in self.players.items()
        ]
        board: View = {}
        personal: View = {}
        remaining = self.start - t if self.phase == "COUNTDOWN" else 0.0
        if self.game and self.phase in ("PLAYING", "PAUSED"):
            board = self.game.public()
            remaining = self.game.deadline - (
                self.elapsed if self.phase == "PAUSED" else t - self.start
            )
            if pid in self.game.players:
                personal = self.game.private(pid)
        if self.game_id == "quiz" and self.phase == "RULES":
            board = {"teams": self.quiz_teams.copy()}
        if self.game and self.phase == "RESULTS":
            board = self.game.result()
        return {
            "v": 1,
            "type": "snapshot",
            "roomId": self.id,
            "phaseId": self.phase_id,
            "roundId": self.round_id,
            "revision": self.rev,
            "lobbyRevision": self.epoch,
            "serverTimeMs": now,
            "deadlineMs": now + round(max(0.0, remaining) * 1000),
            "phase": self.phase,
            "private": personal,
            "me": pid,
            "control": control,
            "public": {
                "players": people,
                "host": self.host,
                "gameId": self.game_id,
                "board": board,
                "requested": self.requested,
                "reason": self.pause_reason,
                "settings": self.settings.model_dump(),
                "rounds": len(self.history),
                "achievements": self.achievements,
                "aborted": self.aborted,
            },
        }
