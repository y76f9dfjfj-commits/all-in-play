import math

from .base import Action, GameSession, View, require
from .sync import SYMBOLS


class Memory(GameSession):
    """Распределённая память с одной коллективной подсказкой."""

    def _start(self, t: float) -> None:
        self.total = self.cfg.fields
        size = 3 + self.level
        self.maximum = self.n * size * self.total
        self.target = math.ceil(self.maximum * 0.6)
        self.cards = self.rng.sample(SYMBOLS, size * self.n)
        self.owners = [p for _ in range(size) for p in self.rng.sample(self.players, self.n)]
        self.votes: list[str] = []
        self.board.update(
            owners=self.owners,
            columns=max(size, self.n),
            preview=self.cards,
            filled=[],
            votes=[],
            used=False,
        )
        self._set("memorize", t + size * 4 + [5, 0, -3][self.pace])

    def private(self, p: str) -> View:
        """На этапе запоминания телефон получает только метку."""
        return dict(super().private(p), mark=self.players.index(p) + 1)

    def act(self, p: str, a: Action, t: float) -> None:
        """Обновляет только клетки владельца."""
        require(self.stage == "recall", "STALE_PHASE")
        v = self.views[p]
        if a.action == "memory_reopen":
            self.ready.discard(p)
        elif a.action == "memory_lock":
            self._confirm(p, t)
        elif a.action == "memory_hint":
            require(not self.board["used"] and p not in self.votes)
            if not self.votes:
                require(p not in self.ready)
            self.votes.append(p)
            self.board["votes"] = self.votes
            if len(self.votes) == 2:
                who = self.votes[0]
                i = self.rng.choice(self.views[who]["cells"])
                self.board.update(used=True, hint={str(i): self.cards[i]})
                self.left = self.deadline - t
                self._set("hint", t + 3)
        else:
            require(p not in self.ready and a.index in v["cells"])
            if a.action == "memory_clear":
                v["placed"].pop(str(a.index), None)
            else:
                require(
                    a.action == "memory_place"
                    and a.value in v["options"]
                    and a.value not in v["placed"].values()
                )
                v["placed"][str(a.index)] = a.value
            self.board["filled"] = [int(i) for u in self.views.values() for i in u["placed"]]

    def _reveal(self, t: float) -> None:
        if self.stage == "memorize":
            del self.board["preview"]
            for p, v in self.views.items():
                cells = [i for i, k in enumerate(self.owners) if p == k]
                options = [self.cards[i] for i in cells] + self.rng.sample(
                    [s for s in SYMBOLS if s not in self.cards], 2 + self.level
                )
                self.rng.shuffle(options)
                v.update(cells=cells, placed={}, options=options)
            self._set("recall", t + 25 + 5 * self.level + [5, 0, -5][self.pace])
        elif self.stage == "hint":
            del self.board["hint"]
            self._set("recall", t + self.left)
        else:
            matches = [
                i
                for i, k in enumerate(self.owners)
                if self.views[k]["placed"].get(str(i)) == self.cards[i]
            ]
            self.score += len(matches)
            self.board.update(matches=matches, answers=self.cards)
            super()._reveal(t)
