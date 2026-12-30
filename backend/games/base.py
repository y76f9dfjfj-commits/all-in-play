from dataclasses import dataclass
from random import Random
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

type View = dict[str, Any]


class Settings(BaseModel):
    """Параметры, общие для комнаты."""

    model_config = ConfigDict(extra="forbid", strict=True)
    level: int = Field(default=0, ge=0, le=2)
    pace: int = Field(default=0, ge=0, le=2)
    competitive: bool = False
    winter: bool = False
    reduced: bool = False
    duration: Literal[120, 180, 240, 300] = 180
    fields: Literal[3, 5] = 5


class Action(BaseModel):
    """Проверенные аргументы команды."""

    model_config = ConfigDict(extra="forbid", strict=True, str_max_length=100)
    action: str
    puzzleId: str = ""
    questionId: str = ""
    optionId: str = ""
    value: str = ""
    key: str = ""
    index: int = -1
    version: int = -1
    settings: Settings | None = None
    confirmed: bool = False


class Invalid(Exception):
    """Причина отклонения команды для клиента."""


def require(condition: object, code: str = "INVALID_OPTION") -> None:
    """Останавливает команду до изменения состояния."""
    if not condition:
        raise Invalid(code)


@dataclass(frozen=True)
class GameDefinition:
    """Метаданные карточки и фабрика партии."""

    title: str
    goal: str
    controller: str
    game: type["GameSession"]
    competition: bool = False


class GameSession:
    """Время измеряется в активных секундах от начала партии."""

    stage = "active"
    score = 0
    target = 0
    total = 1
    number = 0
    done = False
    deadline: float = 0
    phase = 0
    reveal_time: float = 3
    maximum = 0

    def __init__(self, players: list[str], settings: Settings, seed: int, rotation: int = 0):
        self.players = players
        self.n = len(players)
        self.cfg = settings
        self.level = settings.level
        self.pace = settings.pace
        self.rng = Random(seed)
        self.rotation = rotation
        self.points = dict.fromkeys(players, 0)
        self.archive: list[View] = []
        self._next(0)

    def _next(self, t: float) -> None:
        if self.number == self.total:
            self.done = True
            return
        self.number += 1
        self.ready: set[str] = set()
        self.views: dict[str, View] = {p: {} for p in self.players}
        self.board: View = {}
        self._start(t)

    def _start(self, t: float) -> None:
        raise NotImplementedError

    def _set(self, stage: str, deadline: float) -> None:
        self.phase += 1
        self.stage = stage
        self.deadline = deadline

    def _reveal(self, t: float) -> None:
        self._set("reveal", t + self.reveal_time)

    def advance(self, t: float) -> None:
        """Обрабатывает границы фаз до приёма нового действия."""
        while not self.done and t >= self.deadline:
            if self.stage == "reveal":
                self._next(self.deadline)
            else:
                self._reveal(self.deadline)

    def act(self, p: str, a: Action, t: float) -> None:
        """Применяет одно действие участника."""
        raise Invalid("STALE_PHASE")

    def _confirm(self, p: str, t: float) -> None:
        self.ready.add(p)
        if len(self.ready) == self.n:
            self._reveal(t)

    def public(self) -> View:
        """Возвращает только общие данные и раскрытые ответы."""
        return dict(
            self.board,
            stage=self.stage,
            score=self.score,
            target=self.target,
            maximum=self.maximum,
            number=self.number,
            total=self.total,
            ready=list(self.ready),
        )

    def private(self, p: str) -> View:
        """Возвращает проекцию для одного телефона."""
        return dict(self.views[p], confirmed=p in self.ready)

    def result(self) -> View:
        """Фиксирует итоговые показатели и коллекции."""
        return {
            "score": self.score,
            "target": self.target,
            "maximum": self.maximum,
            "archive": self.archive,
            "points": self.points if self.cfg.competitive else {},
        }
