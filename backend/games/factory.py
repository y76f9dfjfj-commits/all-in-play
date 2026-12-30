from dataclasses import dataclass

from .base import Action, GameSession, View, require

OPTIONS = (
    ("Мишка", "Робот", "Утёнок", "Заяц", "Кот"),
    (
        "Синий · полосы",
        "Красный · точки",
        "Зелёный · волны",
        "Жёлтый · клетки",
        "Сиреневый · звёзды",
    ),
    ("Квадрат", "Круг", "Звезда", "Сердце", "Ромб"),
    ("Домик", "Ёлка", "Луна", "Солнце", "Облако"),
    ("Винт", "Шестерёнка", "Пружина"),
)


@dataclass
class Order:
    """Стадия указывает число уже установленных деталей."""

    key: str
    parts: tuple[str, ...]
    stage: int
    version: int = 0
    misses: int = 0

    def preview(self) -> View:
        """На конвейере виден только собранный фрагмент."""
        return {"key": self.key, "parts": self.parts[: self.stage]}


class Factory(GameSession):
    """Четыре очереди с дополнительной работой для свободных станций."""

    reveal_time = 5

    def _start(self, t: float) -> None:
        self.interval = (9, 7, 6)[self.n - 2] * (1.25, 1, 0.85)[self.pace]
        self.next_order = self.interval
        self.target = round(
            (14, 19, 24)[self.n - 2] * (0.8, 1, 1.15)[self.pace] * self.cfg.duration / 180
        )
        self._set("active", t + self.cfg.duration)
        self.queues: list[list[Order]] = [[], [], [], []]
        self.board.update(change=0, reserveBonus=0, reserveProgress=0, finished=[])
        self.serial = 0
        self.spares: dict[str, Order] = {}
        self.cooldown = dict.fromkeys(self.players, 0.0)
        groups = [[i] for i in range(4)]
        if self.n == 2:
            groups = [[0, 1], [2, 3]]
        if self.n == 3:
            pair = self.rotation % 3
            groups = [[pair, pair + 1]] + [[i] for i in range(4) if i not in (pair, pair + 1)]
        for i, stations in enumerate(groups):
            p = self.players[(i + self.rotation) % self.n]
            self.views[p].update(assignedStations=stations, feedback="")
        for stage in reversed(range(4)):
            self._add(stage)
            self._add(stage)
        self._refresh(t)

    def _add(self, stage: int) -> None:
        self.serial += 1
        parts = tuple(self.rng.choice(choices) for choices in OPTIONS[:4])
        self.queues[stage].append(Order(f"{self.serial:03}", parts, stage))

    def _current(self, p: str) -> Order | None:
        # Объединённая лента обслуживает самый ранний из доступных заказов.
        stations = self.views[p]["assignedStations"]
        return min(
            (o for i in stations for o in self.queues[i] if o.stage == i),
            key=lambda o: o.key,
            default=None,
        )

    def _transfer(self) -> None:
        # Завершённые детали ждут внутри лимита станции. Освобождение
        # последней ячейки может разблокировать сразу все три перехода.
        for stage in (2, 1, 0):
            current = self.queues[stage]
            following = self.queues[stage + 1]
            while current and current[0].stage > stage and len(following) < 6:
                following.append(current.pop(0))

    def _refresh(self, t: float) -> None:
        self.board["change"] += 1
        self.board["queueDepths"] = [len(q) for q in self.queues]
        self.board["stageOrders"] = [[o.preview() for o in q] for q in self.queues]
        for p, v in self.views.items():
            task = self._current(p)
            if task is None:
                if p not in self.spares and t >= self.cooldown[p]:
                    key = f"R{self.board['change']}-{self.players.index(p)}"
                    self.spares[p] = Order(key, (self.rng.choice(OPTIONS[4]),), 4)
                task = self.spares.get(p)
            if task is None:
                v["currentTask"] = None
                continue
            existing = v.get("currentTask")
            if existing and existing["key"] == task.key and existing["version"] == task.version:
                continue
            stage = task.stage
            target = task.parts[stage] if stage < 4 else task.parts[0]
            count = 3 if self.n == 2 or stage == 4 else self.level + 3
            choices = [target] + self.rng.sample(
                [x for x in OPTIONS[stage] if x != target], count - 1
            )
            self.rng.shuffle(choices)
            if existing and existing["key"] == task.key and existing["station"] == stage:
                choices = existing["options"]
            v["currentTask"] = {
                "key": task.key,
                "station": stage,
                "version": task.version,
                "targetOption": target,
                "options": choices,
                "hint": task.misses >= 2,
                "retry": task.misses > 0,
            }

    def advance(self, t: float) -> None:
        """Добавляет заказы до лимита и открывает резерв после перерыва."""
        if self.stage == "active":
            changed = False
            while self.next_order <= t and self.next_order < self.deadline:
                if len(self.queues[0]) < 6:
                    self._add(0)
                    changed = True
                self.next_order += self.interval
            if changed or any(
                not v["currentTask"] and t >= self.cooldown[p] for p, v in self.views.items()
            ):
                self._refresh(t)
        super().advance(t)

    def act(self, p: str, a: Action, t: float) -> None:
        """Проверяет владельца, стадию и версию до установки детали."""
        require(self.stage == "active" and t < self.deadline, "STALE_PHASE")
        require(p in self.views, "NOT_ACTIVE")
        v = self.views[p]
        task = v["currentTask"]
        require(task and task["key"] == a.key and task["version"] == a.version, "STALE_TASK")
        reserve = task["station"] == 4
        require(a.action == ("factory_reserve" if reserve else "factory_choose"))
        require(a.value in task["options"])
        order = self.spares[p] if reserve else self._current(p)
        assert order is not None
        order.version += 1
        if a.value != task["targetOption"]:
            order.misses += 1
            v["feedback"] = "Примерь ещё раз"
        elif reserve:
            del self.spares[p]
            self.cooldown[p] = t + 2
            bonus, progress = divmod(self.board["reserveProgress"] + 1, 3)
            self.board["reserveBonus"] += bonus
            self.board["reserveProgress"] = progress
            v["feedback"] = "Запас пополнен!"
        else:
            order.misses = 0
            order.stage += 1
            if order.stage == 4:
                self.queues[3].remove(order)
                self.score += 1
                self.board["finished"] = (self.board["finished"] + [order.preview()])[-5:]
                v["feedback"] = "На складе!"
            else:
                v["feedback"] = "Отлично!"
            self._transfer()
        self._refresh(t)
