from .base import Action, GameSession, View, require

COLORS = ["красный", "синий", "зелёный", "жёлтый"]
PLACES = ["слева", "справа", "в центре", "у окна"]
ITEMS = [
    "колокольчик",
    "книга",
    "чашка",
    "звезда",
    "фонарь",
    "шар",
    "конфета",
    "снежинка",
    "ключ",
    "яблоко",
    "барабан",
    "зонт",
    "часы",
    "бантик",
    "носок",
    "шапка",
    "письмо",
    "игрушка",
    "пряник",
    "корзина",
]


class Witnesses(GameSession):
    """Четыре общие сценки с индивидуальными вопросами."""

    reveal_time = 8

    def availability(self, available: set[str], t: float) -> None:
        if self.stage not in ("ready", "observe", "answer") or not available:
            return
        for q, owner in list(self.owners.items()):
            if owner not in available and q not in self.selected:
                replacement = min(
                    (p for p in self.players if p in available),
                    key=lambda p: sum(v == p for v in self.owners.values()),
                )
                self.owners[q] = replacement
                self.ready.discard(replacement)
                self.board["change"] = self.board.get("change", 0) + 1
        if self.stage == "answer" and available <= self.ready:
            self._reveal(t)

    def pause_observation(self, t: float) -> None:
        if self.stage == "observe":
            self.board.pop("scene", None)
            self._set("ready", t + 3)

    def _start(self, t: float) -> None:
        self.total = 4
        self.maximum = 16
        self.target = 10
        self.scene: View = {
            "background": (self.rotation + self.number - 1) % 4,
            "gifts": self.rng.randint(1, 4),
            "candles": self.rng.randint(1, 4),
            "scarves": self.rng.sample(COLORS, 3),
            "place": self.rng.choice(PLACES),
            "items": self.rng.sample(ITEMS, 3),
            "decorations": self.rng.sample(ITEMS, 2 + 4 * self.level),
        }
        self.questions: list[View] = []
        self.correct: dict[str, str] = {}
        self.owners: dict[str, str] = {}
        self._question(
            "gifts", "Сколько было подарков?", ["1", "2", "3", "4"], str(self.scene["gifts"])
        )
        self._question(
            "candles", "Сколько было свечей?", ["1", "2", "3", "4"], str(self.scene["candles"])
        )
        self._question(
            "scarf", "Какого цвета шарф у левого персонажа?", COLORS, self.scene["scarves"][0]
        )
        if self.level == 0:
            self._question(
                "detail", "Какого цвета шарф у правого персонажа?", COLORS, self.scene["scarves"][2]
            )
        elif self.level == 1:
            self._question("detail", "Где стояла ёлка?", PLACES, self.scene["place"])
        else:
            item = self.scene["items"][1]
            self._question(
                "detail",
                "Что держал средний персонаж?",
                [item] + self.rng.sample([x for x in ITEMS if x != item], 3),
                item,
            )
        for i, q in enumerate(self.questions):
            self.owners[q["id"]] = self.players[(i + self.number - 1) % self.n]
        self.selected: dict[str, str] = {}
        self._set("ready", t + 3)

    def _question(self, key: str, text: str, options: list[str], correct: str) -> None:
        choices = list(options)
        self.rng.shuffle(choices)
        self.questions.append(
            {
                "id": key,
                "text": text,
                "options": [{"id": x, "text": x} for x in choices]
                + [{"id": "unknown", "text": "Не помню"}],
            }
        )
        self.correct[key] = correct

    def private(self, p: str) -> View:
        answering = self.stage == "answer"
        return dict(
            super().private(p),
            questions=[
                dict(q, selectedId=self.selected.get(q["id"]))
                for q in self.questions
                if answering and self.owners[q["id"]] == p
            ],
            allowedActions=(["reopen"] if p in self.ready else ["answer", "confirm"])
            if answering
            else [],
        )

    def act(self, p: str, a: Action, t: float) -> None:
        require(self.stage == "answer", "STALE_PHASE")
        require(p in self.players)
        if a.action == "reopen":
            self.ready.discard(p)
        elif a.action == "confirm":
            require(all(q in self.selected for q, owner in self.owners.items() if owner == p))
            self.ready.add(p)
            if set(self.owners.values()) <= self.ready:
                self._reveal(t)
        else:
            require(a.action == "answer" and p not in self.ready)
            require(self.owners.get(a.questionId) == p)
            question = next(q for q in self.questions if q["id"] == a.questionId)
            require(a.optionId in [o["id"] for o in question["options"]])
            self.selected[a.questionId] = a.optionId

    def _reveal(self, t: float) -> None:
        if self.stage == "ready":
            self.board["scene"] = self.scene
            self._set("observe", t + [15, 10, 7][self.level])
        elif self.stage == "observe":
            self.board.pop("scene", None)
            self._set("answer", t + [45, 30, 20][self.pace])
        elif self.stage == "answer":
            details = [
                {
                    "id": q["id"],
                    "text": q["text"],
                    "selected": self.selected.get(q["id"], "unknown"),
                    "correct": self.correct[q["id"]],
                    "match": self.selected.get(q["id"]) == self.correct[q["id"]],
                }
                for q in self.questions
            ]
            self.score += sum(d["match"] for d in details)
            self.board.update(scene=self.scene, details=details)
            super()._reveal(t)
