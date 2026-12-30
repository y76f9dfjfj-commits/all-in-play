from dataclasses import dataclass, field

from .base import Action, GameSession, View, require

POINTS = {"coin": 1, "gem": 2, "relic": 3}
MARKS = ("anchor", "shell", "sun", "palm", "fish", "wave")


@dataclass
class Sector:
    """Содержимое тайников хранится только на сервере."""

    contents: list[str]
    budget: int
    opened: set[int]
    hints: set[int] = field(default_factory=set)
    next_at: float = 0.0
    puzzle: View = field(default_factory=dict)
    assists: int = 0
    version: int = 0
    feedback: str = ""

    def map(self, own: bool = False) -> list[str]:
        """Показывает подсказки только на личной карте."""
        return [
            cell if i in self.opened else "hint" if own and i in self.hints else "closed"
            for i, cell in enumerate(self.contents)
        ]

    def hidden(self) -> list[int]:
        """Возвращает только ещё не найденные сокровища."""
        return [
            i for i, kind in enumerate(self.contents) if i not in self.opened and kind in POINTS
        ]

    def extra(self) -> bool:
        """Не позволяет получить больше ходов, чем закрытых клеток."""
        if self.budget + len(self.opened) >= len(self.contents):
            return False
        self.budget += 1
        return True


class Treasure(GameSession):
    """Параллельное исследование секторов с общими находками."""

    def _start(self, t: float) -> None:
        hard = self.level == 2
        self.side = 5 if hard else 4
        self.target = (13 if hard else 8) * self.n
        self.cooldown = (0.5, 0.4, 0.32)[self.pace]
        counts = (8, 3, 2, 5, 3, 2, 1) if hard else (5, 2, 1, 3, 2, 1, 1)
        kinds = ("coin", "gem", "relic", "compass", "gift", "sock", "knot")
        pool = ["camp"] + [
            kind for kind, count in zip(kinds, counts, strict=True) for _ in range(count)
        ]
        self.sectors: dict[str, Sector] = {}
        for p in self.players:
            contents = self.rng.sample(pool, len(pool))
            s = Sector(contents, 16 if hard else 10, {contents.index("camp")})
            self.sectors[p] = s
            self._hint(s)
        self.board.update(
            side=self.side,
            sectorLabels=self.players,
            gift=None,
            collection=dict.fromkeys(POINTS, 0),
        )
        self._set("active", t + self.cfg.duration)

    def _hint(self, s: Sector) -> None:
        choices = [i for i in s.hidden() if i not in s.hints]
        if choices:
            s.hints.add(self.rng.choice(choices))
            s.feedback = "Компас нашёл ценную клетку"
        elif s.extra():
            s.feedback = "Дополнительный ход!"
        else:
            s.feedback = "Все оставшиеся клетки доступны"

    def _award(self, p: str, amount: int) -> None:
        self.score += amount
        self.points[p] += amount

    def _gift(self, p: str) -> None:
        candidates = [q for q, s in self.sectors.items() if q != p and s.hidden()]
        source = self.sectors[p]
        if not candidates:
            self._award(p, 1)
            source.feedback = "Подарок в сундук · +1"
            return
        q = self.rng.choice(candidates)
        dest = self.sectors[q]
        self.board["gift"] = {
            "id": sum(len(v.opened) for v in self.sectors.values()),
            "source": p,
            "recipient": q,
        }
        source.feedback = "Подарок отправлен!"
        if self.cfg.competitive:
            # Соперники получают симметричный бонус.
            if (
                source.budget
                and dest.budget
                and all(len(s.hidden()) > len(s.hints) for s in (source, dest))
            ):
                self._hint(source)
                self._hint(dest)
                source.feedback = dest.feedback = "Парный подарок · подсказка"
            else:
                self._award(p, 1)
                self._award(q, 1)
                source.feedback = dest.feedback = "Парный подарок · +1"
            return
        if not dest.budget:
            dest.extra()
            dest.feedback = "Подарок команды · ещё один ход"
        else:
            self._hint(dest)

    def _puzzle(self, s: Sector, kind: str) -> None:
        options = self.rng.sample(MARKS, 3)
        s.version += 1
        s.puzzle = {
            "kind": kind,
            "target": self.rng.choice(options),
            "options": options,
            "version": s.version,
        }

    def _solve(self, p: str, a: Action) -> None:
        s = self.sectors[p]
        require(s.puzzle and a.version == s.version, "STALE_TASK")
        require(a.value in s.puzzle["options"])
        if a.value != s.puzzle["target"]:
            s.feedback = "Посмотри на форму и попробуй ещё"
            return
        if s.puzzle["kind"] == "knot":
            self._award(p, 1)
            self.board["collection"]["coin"] += 1
            s.feedback = "Узел развязан · +1"
        else:
            s.assists += 1
            s.extra()
            if len(s.hidden()) > len(s.hints):
                self._hint(s)
            s.feedback = "Компас команды · ещё один ход"
        s.puzzle = {}

    def _open(self, p: str, i: int, t: float) -> None:
        s = self.sectors[p]
        require(not s.puzzle and s.budget and 0 <= i < len(s.contents) and i not in s.opened)
        require(t >= s.next_at, "SLOW_DOWN")
        s.opened.add(i)
        s.hints.discard(i)
        s.budget -= 1
        s.next_at = t + self.cooldown
        kind = s.contents[i]
        if kind in POINTS:
            self._award(p, POINTS[kind])
            self.board["collection"][kind] += 1
            s.feedback = {"coin": "Монета · +1", "gem": "Кристалл · +2", "relic": "Артефакт · +3"}[
                kind
            ]
        elif kind == "knot":
            self._puzzle(s, "knot")
            s.feedback = "Морской узел! Найди парную метку"
        elif kind == "compass":
            self._hint(s)
        elif kind == "gift":
            self._gift(p)
        else:
            s.feedback = "Одинокий носок! Ищем дальше"

    def act(self, p: str, a: Action, t: float) -> None:
        """Принимает только открытие в собственном секторе или решение текущей загадки."""
        require(self.stage == "active" and t < self.deadline, "STALE_PHASE")
        require(p in self.sectors and a.key in ("", p), "NOT_ACTIVE")
        s = self.sectors[p]
        if a.action == "treasure_open":
            self._open(p, a.index, t)
        else:
            require(a.action == "treasure_solve_bonus")
            self._solve(p, a)
        if not s.budget and not s.puzzle and s.assists < 2 and len(s.opened) < len(s.contents):
            self._puzzle(s, "compass")
        if not any(v.budget or v.puzzle for v in self.sectors.values()):
            self._reveal(t)

    def public(self) -> View:
        """Показывает находки и общие показатели без скрытых клеток."""
        return {
            **super().public(),
            "collection": self.board["collection"].copy(),
            "revealedMap": {k: v.map() for k, v in self.sectors.items()},
            "points": self.points.copy() if self.cfg.competitive else {},
        }

    def private(self, p: str) -> View:
        """Сохраняет ход и состояние компаса при переподключении."""
        s = self.sectors[p]
        return {
            "ownCells": s.map(True),
            "budget": s.budget,
            "puzzle": s.puzzle.copy() or None,
            "feedback": s.feedback,
            "cooldown": int(self.cooldown * 1000),
        }
