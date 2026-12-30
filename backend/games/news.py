from pathlib import Path
from typing import ClassVar

from pydantic import TypeAdapter

from .base import Action, GameSession, View, require

NEWS = TypeAdapter(dict[str, list[str]]).validate_json(
    (Path(__file__).parents[1] / "content/news.json").read_text()
)
for key, minimum in zip(
    ("Герой", "Место", "Событие", "Последствия"), (32, 24, 32, 24), strict=True
):
    if len(set(NEWS[key])) < minimum or len(set(NEWS[key])) != len(NEWS[key]) or not all(NEWS[key]):
        raise ValueError(key)


class Creative(GameSession):
    """Одновременный выбор четырёх частей с ротацией двойной роли."""

    total = 3
    reveal_time = 6
    fields: ClassVar[dict[str, list[str]]] = NEWS
    prefix = "news"
    times = (18, 15, 12)
    reactions: ClassVar[tuple[str, ...]] = ("Ещё абсурднее", "Аплодисменты", "Удивление")

    def _start(self, t: float) -> None:
        if self.number == 1:
            self.bags = {k: self.rng.sample(v, len(v)) for k, v in self.fields.items()}
        for view in self.views.values():
            view.update(choices={}, selected={}, reaction="")
        for i, k in enumerate(self.fields):
            p = self.players[(self.rotation + self.number - 1 + i) % self.n]
            count = 4 + self.level
            if len(self.bags[k]) < count:
                self.bags[k] = self.rng.sample(self.fields[k], len(self.fields[k]))
            self.views[p]["choices"][k] = [self.bags[k].pop() for _ in range(count)]
        self.board.update(theme=self.number - 1, reactions=[], buttons=self.reactions)
        self._set("active", t + self.times[self.pace] + 5 * (self.n < 4))

    def act(self, p: str, a: Action, t: float) -> None:
        """Принимает только собственные поля до раскрытия."""
        v = self.views[p]
        if a.action == self.prefix + "_react":
            require(a.value in self.reactions and (p in self.ready or self.stage == "reveal"))
            v["reaction"] = a.value
            if self.stage == "reveal":
                self._reactions()
            return
        require(self.stage == "active")
        if a.action == self.prefix + "_reopen":
            self.ready.discard(p)
        elif a.action == self.prefix + "_confirm":
            require(len(v["selected"]) == len(v["choices"]))
            self._confirm(p, t)
        else:
            require(
                a.action == self.prefix + "_choose"
                and p not in self.ready
                and a.value in v["choices"].get(a.key, [])
            )
            v["selected"][a.key] = a.value

    def _reactions(self) -> None:
        self.board["reactions"] = [v["reaction"] for v in self.views.values() if v["reaction"]]

    def _compose(self, d: dict[str, str]) -> View:
        return {"title": f"{d['Герой']} {d['Место']} {d['Событие']}", "text": d["Последствия"]}

    def _reveal(self, t: float) -> None:
        values = {
            k: v["selected"].get(k, self.rng.choice(options))
            for v in self.views.values()
            for k, options in v["choices"].items()
        }
        item = self._compose(values)
        self.archive.append(item)
        self.board.update(item=item)
        self._reactions()
        super()._reveal(t)


class News(Creative):
    """Выпуск с героями мужского рода и согласованными событиями."""
