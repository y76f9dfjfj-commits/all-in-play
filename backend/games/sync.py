from .base import Action, GameSession, require

SYMBOLS = [
    "Кот",
    "Ключ",
    "Яблоко",
    "Месяц",
    "Звезда",
    "Солнце",
    "Дождь",
    "Радуга",
    "Зонт",
    "Чашка",
    "Рыба",
    "Птица",
    "Лист",
    "Пламя",
    "Снежинка",
    "Сердце",
    "Замок",
    "Часы",
    "Книга",
    "Гитара",
    "Барабан",
    "Наушники",
    "Колокол",
    "Подарок",
    "Торт",
    "Конфета",
    "Вишня",
    "Морковь",
    "Пицца",
    "Мороженое",
    "Круассан",
    "Цветок",
    "Дерево",
    "Ракета",
    "Самолёт",
    "Машина",
    "Поезд",
    "Велосипед",
    "Корабль",
    "Якорь",
    "Корона",
    "Бриллиант",
    "Лампа",
    "Камера",
    "Кисть",
    "Ножницы",
    "Очки",
    "Палатка",
]


class Sync(GameSession):
    """Пять замков с единственным общим ключом."""

    total = 5
    maximum = target = 5
    reveal_time = 1.5
    common = ""

    def _start(self, t: float) -> None:
        self.common = self.rng.choice([s for s in SYMBOLS if s != self.common])
        pool = [s for s in SYMBOLS if s != self.common]
        self.rng.shuffle(pool)
        for v in self.views.values():
            options = [self.common] + [pool.pop() for _ in range(3 + 2 * self.level)]
            self.rng.shuffle(options)
            v.update(options=options, selected="")
        self._set("active", t + [25 + 2 * (self.n - 2), 20, 15][self.pace])

    def act(self, p: str, a: Action, t: float) -> None:
        """Фиксирует или открывает заново личный выбор."""
        require(self.stage == "active", "STALE_PHASE")
        v = self.views[p]
        if a.action == "reopen":
            self.ready.discard(p)
        elif a.action == "confirm":
            require(v["selected"])
            self._confirm(p, t)
        else:
            require(a.action == "select_option" and p not in self.ready and a.value in v["options"])
            v["selected"] = a.value

    def _reveal(self, t: float) -> None:
        success = len(self.ready) == self.n and all(
            v["selected"] == self.common for v in self.views.values()
        )
        self.board.update(answer=self.common, success=success)
        self.score += int(success)
        super()._reveal(t)
