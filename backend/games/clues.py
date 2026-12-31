from pathlib import Path

from pydantic import BaseModel, Field, TypeAdapter

from .base import Action, GameSession, Settings, View, require


class ClueCard(BaseModel):
    """Локальный предмет с признаками для проверки однозначности."""

    id: str = Field(pattern=r"^[a-z-]+$")
    name: str
    category: str
    properties: tuple[str, str, str, str]
    clues: tuple[str, str, str, str]
    image: str = Field(pattern=r"^/assets/clues/[a-z-]+\.svg$")
    distractors: list[str] = Field(min_length=5, max_length=5)
    hardDistractors: list[str] = Field(min_length=5, max_length=5)
    easyDistractors: list[str] = Field(min_length=3, max_length=3)

    def option(self) -> View:
        """Возвращает карточку без скрытых признаков."""
        return {"id": self.id, "name": self.name, "image": self.image}


CARDS = TypeAdapter(list[ClueCard]).validate_json(
    (Path(__file__).parents[1] / "content/clues.json").read_text()
)
CONTENT = {c.id: c for c in CARDS}
if len(CONTENT) != len(CARDS) or len(CARDS) < 40 or len({c.category for c in CARDS}) < 5:
    raise ValueError("Угадай по подсказкам: недостаточно уникальных предметов или категорий")
for card in CARDS:
    if not (Path(__file__).parents[2] / "frontend/public" / card.image.lstrip("/")).is_file():
        raise ValueError(f"Нет картинки: {card.id}")
    for distractors in (card.easyDistractors, card.distractors, card.hardDistractors):
        if len(set(distractors + [card.id])) != len(distractors) + 1:
            raise ValueError(f"Повтор варианта: {card.id}")
        choices = [CONTENT[key] for key in distractors]
        if any(c.properties == card.properties or c.category != card.category for c in choices):
            raise ValueError(f"Неоднозначный предмет: {card.id}")
        if any(
            not any(c.properties[i] == prop for c in choices)
            for i, prop in enumerate(card.properties)
        ):
            raise ValueError(f"Одиночная подсказка выдаёт ответ: {card.id}")


class Clues(GameSession):
    """Пять предметов, личные подсказки и две общие попытки."""

    total = maximum = target = 5
    reveal_time = 7

    def __init__(self, players: list[str], settings: Settings, seed: int, rotation: int = 0):
        self.available = set(players)
        self.offline_since: dict[str, float] = {}
        self.excluded: set[str] = set()
        super().__init__(players, settings, seed, rotation)

    def avoid_recent(self, recent: list[str]) -> None:
        """Выбирает новую пятёрку без недавних предметов, пока хватает контента."""
        pool = [c for c in CARDS if c.id not in recent]
        self.cards = self.rng.sample(pool if len(pool) >= self.total else CARDS, self.total)
        self._start(0)

    def _start(self, t: float) -> None:
        if not hasattr(self, "cards"):
            self.cards = self.rng.sample(CARDS, self.total)
        self.card = self.cards[self.number - 1]
        keys = [self.card.easyDistractors, self.card.distractors, self.card.hardDistractors][
            self.level
        ]
        self.options = [CONTENT[key].option() for key in [self.card.id, *keys]]
        self.rng.shuffle(self.options)
        self.owners = [self.players[(i + self.number - 1) % self.n] for i in range(4)]
        self.selected: dict[str, str] = {}
        self.attempts = 2
        self.disagree = False
        self.success = False
        self._set("active", t + [90, 60, 45][self.pace])
        self._redistribute()

    def availability(self, available: set[str], t: float) -> None:
        """Отсчитывает отключение в активных секундах, сохраняя краткий reconnect."""
        self.available = available
        for p in self.players:
            if p in available:
                self.offline_since.pop(p, None)
            else:
                self.offline_since.setdefault(p, t)

    def _redistribute(self) -> None:
        recipients = [p for p in self.players if p in self.available]
        if not recipients:
            return
        for i, p in enumerate(self.owners):
            if p in self.excluded:
                recipient = min(recipients, key=self.owners.count)
                self.owners[i] = recipient
                self.ready.discard(recipient)

    def advance(self, t: float) -> None:
        """Передаёт подсказки после 15 секунд и обрабатывает конец времени."""
        excluded = {p for p, since in self.offline_since.items() if t - since > 15}
        if excluded != self.excluded:
            self.excluded = excluded
            if self.stage == "active":
                self._redistribute()
                self.ready.difference_update(excluded)
                self.disagree = False
                self.board["change"] = self.board.get("change", 0) + 1
                if t < self.deadline:
                    self._consensus(t)
        super().advance(t)

    def act(self, p: str, a: Action, t: float) -> None:
        """Проверяет выбор и фиксирует только общее совпадение."""
        require(p in self.players and p not in self.excluded, "FORBIDDEN")
        require(self.stage == "active" and t < self.deadline and not self.done, "STALE_PHASE")
        if a.action == "reopen":
            self.ready.discard(p)
            self.disagree = False
        elif a.action == "confirm":
            require(p in self.selected)
            self.ready.add(p)
            self._consensus(t)
        else:
            require(a.action == "select_option" and p not in self.ready)
            require(a.optionId in {o["id"] for o in self.options})
            self.selected[p] = a.optionId

    def _consensus(self, t: float) -> None:
        voters = set(self.players) - self.excluded
        if not voters or not voters <= self.ready:
            return
        choices = {self.selected[p] for p in voters}
        self.disagree = len(choices) > 1
        if self.disagree:
            return
        answer = choices.pop()
        self.success = answer == self.card.id
        self.attempts -= 1
        if self.success or not self.attempts:
            self._reveal(t)
        else:
            self.options = [o for o in self.options if o["id"] != answer]
            self.selected.clear()
            self.ready.clear()
            self.phase += 1

    def _reveal(self, t: float) -> None:
        self.score += int(self.success)
        super()._reveal(t)

    def public(self) -> View:
        """Скрывает ответ, признаки и личные голоса до раскрытия."""
        result = dict(
            super().public(),
            itemIndex=self.number,
            itemTotal=self.total,
            deadline=self.deadline,
            category=self.card.category,
            options=self.options,
            readyPlayerIds=sorted(self.ready),
            attemptsLeft=self.attempts,
            solvedCount=self.score,
            disagree=self.disagree,
        )
        if self.stage == "reveal":
            result.update(
                answer=self.card.option(), clues=list(self.card.clues), success=self.success
            )
        return result

    def private(self, p: str) -> View:
        """Отдаёт только назначенные этому игроку подсказки и его выбор."""
        active = self.stage == "active" and p not in self.excluded and not self.done
        return {
            "myClues": [clue for clue, owner in zip(self.card.clues, self.owners) if owner == p],
            "selectedId": self.selected.get(p, ""),
            "confirmed": p in self.ready,
            "allowedActions": (["reopen"] if p in self.ready else ["select_option", "confirm"])
            if active
            else [],
        }
