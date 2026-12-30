from .base import Action, GameSession, View, require

INGREDIENTS = {
    "Растения": ("Мята", "Ягода", "Клевер", "Ромашка"),
    "Кристаллы": ("Янтарь", "Ледышка", "Алмаз", "Рубин"),
    "Порошки": ("Пыльца", "Искры", "Снег", "Звёзды"),
    "Эссенции": ("Роса", "Туман", "Солнце", "Радуга"),
}
TITLES = (
    "Прыгучий пузырь",
    "Крошка-великан",
    "Пушистый вихрь",
    "Лунный лимонад",
    "Звонкая радуга",
    "Бархатный гром",
    "Облачный мёд",
    "Невидимка",
    "Пружинка",
    "Море улыбок",
    "Хвост кометы",
    "Мятный полёт",
)
if len(set(TITLES)) < 12 or len({i for group in INGREDIENTS.values() for i in group}) != 16:
    raise ValueError("Неполная лаборатория")


class Potion(GameSession):
    """Совместные рецепты с независимой ревизией каждого котла."""

    def _start(self, t: float) -> None:
        self.target = round(
            (8 + 2 * self.n - 2 * self.level) * (0.8, 1, 1.2)[self.pace] * self.cfg.duration / 180
        )
        self._set("active", t + self.cfg.duration)
        self.pots: dict[str, View] = {}
        self.serial = 0
        self.versions: dict[str, int] = {}
        self.hints: dict[tuple[str, int], int] = {}
        self.spark_after = dict.fromkeys(self.players, 0.0)
        self.spark_version = dict.fromkeys(self.players, 0)
        self.board.update(sparks=0)
        for i, v in enumerate(self.views.values()):
            groups = [k for j, k in enumerate(INGREDIENTS) if (j + self.rotation) % self.n == i]
            available = {
                k: self.rng.sample(INGREDIENTS[k], 4 if self.level == 2 else 3) for k in groups
            }
            v.update(
                assignedGroups=groups,
                allowedIngredients=available,
                feedback="",
                optionalSparkTask=None,
            )
        for key in "ABC"[: self.n]:
            self._new_recipe(key)
        self._refresh()

    def _new_recipe(self, key: str) -> None:
        self.serial += 1
        self.versions[key] = self.serial
        extras = (
            self.rng.sample(list(INGREDIENTS), self.rng.randrange(3)) if self.level == 2 else []
        )
        slots = []
        for v in self.views.values():
            groups = v["assignedGroups"]
            if not self.level:
                groups = [groups[(self.serial - 1) % len(groups)]]
            for group in groups:
                for value in self.rng.sample(
                    v["allowedIngredients"][group], 1 + int(group in extras)
                ):
                    slots.append({"group": group, "ingredient": value, "filled": False})
        names = [name for name in TITLES if all(p["title"] != name for p in self.pots.values())]
        self.pots[key] = {
            "key": key,
            "title": self.rng.choice(names),
            "slots": slots,
            "event": 0,
            "effect": "idle",
        }

    def _new_spark(self, p: str) -> None:
        self.spark_version[p] += 1
        x, y = self.rng.sample(
            [item for group in self.views[p]["allowedIngredients"].values() for item in group], 2
        )
        self.views[p]["optionalSparkTask"] = {
            "version": self.spark_version[p],
            "choices": self.rng.sample([x, x, y], 3),
        }

    def _refresh(self) -> None:
        for p, v in self.views.items():
            v["pendingSlots"] = [
                dict(
                    slot,
                    key=k,
                    index=i,
                    version=self.versions[k],
                    hint=self.hints.get((k, i), 0) >= 2,
                )
                for k, pot in self.pots.items()
                for i, slot in enumerate(pot["slots"])
                if not slot["filled"] and slot["group"] in v["assignedGroups"]
            ]
            if v["pendingSlots"]:
                v["optionalSparkTask"] = None
            elif v["optionalSparkTask"] is None:
                self._new_spark(p)

    def _spark(self, p: str, a: Action, t: float) -> None:
        v = self.views[p]
        task = v["optionalSparkTask"]
        require(task and task["version"] == a.version, "STALE_TASK")
        require(t >= self.spark_after[p], "SLOW_DOWN")
        require(a.key in ("0", "1", "2") and 0 <= a.index < 3 and a.index != int(a.key))
        if task["choices"][a.index] != task["choices"][int(a.key)]:
            v["feedback"] = "Поищи два одинаковых символа"
            return
        self.board["sparks"] += 1
        self.spark_after[p] = t + 3
        v["feedback"] = "Искра в общей копилке!"
        self._new_spark(p)

    def act(self, p: str, a: Action, t: float) -> None:
        """Проверяет владельца, слот и версию перед изменением рецепта."""
        require(not self.done and t < self.deadline, "STALE_PHASE")
        require(p in self.views, "NOT_ACTIVE")
        if a.action == "potion_spark":
            self._spark(p, a, t)
            return
        require(a.action == "potion_add" and a.key in self.pots)
        require(self.versions[a.key] == a.version, "STALE_TASK")
        v = self.views[p]
        pot = self.pots[a.key]
        require(0 <= a.index < len(pot["slots"]))
        slot = pot["slots"][a.index]
        require(not slot["filled"], "STALE_TASK")
        require(slot["group"] in v["assignedGroups"], "FORBIDDEN")
        require(a.value in v["allowedIngredients"][slot["group"]])
        address = (a.key, a.index)
        if a.value != slot["ingredient"]:
            self.hints[address] = self.hints.get(address, 0) + 1
            pot.update(effect="smoke", event=pot["event"] + 1)
            v["feedback"] = "Бульк! Попробуй ещё"
        else:
            slot["filled"] = True
            self.hints.pop(address, None)
            v["feedback"] = "Добавлено в котёл " + a.key
            pot.update(effect="drop", event=pot["event"] + 1)
            if all(s["filled"] for s in pot["slots"]):
                self.score += 1
                self._new_recipe(a.key)
                self.pots[a.key].update(
                    effect=self.rng.choice(("balloon", "twirl", "stretch", "tiny", "hop")),
                    event=pot["event"],
                )
                v["feedback"] = "Зелье готово!"
        self._refresh()

    def public(self) -> View:
        """Показывает ингредиенты, не раскрывая распределение игроков."""
        return dict(
            super().public(),
            cauldrons=[dict(c, slots=[s.copy() for s in c["slots"]]) for c in self.pots.values()],
            completedCount=self.score,
        )

    def _reveal(self, t: float) -> None:
        self.done = True
