from .base import Action, GameSession, View, require
from .cipher_puzzles import generate


class Cipher(GameSession):
    """Три замка с независимыми заданиями и взаимопомощью."""

    total = 3
    target = maximum = 3

    def _start(self, t: float) -> None:
        if self.number == 1:
            self.serial = 0
            self.absent: dict[str, float] = {}
            self.online = set(self.players)
        self.cells: list[View] = []
        for index, kind in enumerate(("sequence", "maze", "shape", "pattern")):
            self.cells.append(
                {
                    "owner": self.players[(index + self.number - 1) % self.n],
                    "kind": kind,
                    "opened": False,
                    "symbol": self.rng.randrange(10),
                    "retry": None,
                    "disabled": [],
                }
            )
            self._generate(index)
        self.board.update(change=0, openedSymbols=[None] * 4)
        self._set("active", t + [90, 70, 50][self.pace])
        self._refresh()

    def _generate(self, index: int) -> None:
        cell = self.cells[index]
        puzzle, answer = generate(cell["kind"], self.level, self.rng)
        self.serial += 1
        puzzle["id"] = str(self.serial)
        cell.update(puzzle=puzzle, answer=answer, disabled=[], retry=None)

    def _refresh(self) -> None:
        self.ready = {
            p
            for p in self.players
            if not any(c["owner"] == p and not c["opened"] for c in self.cells)
        }
        self.board.update(
            lockIndex=self.number,
            lockTotal=3,
            deadline=self.deadline,
            readyPlayerIds=list(self.ready),
            openedLocks=self.score,
            openedSymbols=[c["symbol"] if c["opened"] else None for c in self.cells],
        )
        self.board["change"] += 1

    def availability(self, online: set[str], t: float) -> None:
        """Считает отключение в активном времени, сохраняя отсчёт на паузе."""
        self.online = online
        for p in self.players:
            if p in online:
                self.absent.pop(p, None)
            else:
                self.absent.setdefault(p, t)

    def advance(self, t: float) -> None:
        """Обновляет повторные задания и передаёт оставшиеся ячейки."""
        super().advance(t)
        if self.done or self.stage != "active":
            return
        for index, cell in enumerate(self.cells):
            if cell["opened"]:
                continue
            if cell["retry"] is not None and t >= cell["retry"]:
                self._generate(index)
                self._refresh()
            if (
                cell["owner"] in self.absent
                and t - self.absent[cell["owner"]] >= 15
                and self.online
            ):
                cell["owner"] = min(
                    (p for p in self.players if p in self.online),
                    key=lambda p: sum(c["owner"] == p and not c["opened"] for c in self.cells),
                )
                self._refresh()

    def private(self, p: str) -> View:
        """Показывает только первую нерешённую ячейку владельца."""
        left = [c for c in self.cells if c["owner"] == p and not c["opened"]]
        current = left[0] if left else None
        actions = (
            []
            if self.stage != "active"
            else ["send_hint"]
            if not current and self._hint_targets()
            else ["submit_answer"]
            if current and current["retry"] is None
            else []
        )
        return {
            "puzzle": current["puzzle"] if current else None,
            "disabledOptions": current["disabled"] if current else [],
            "cellsLeft": len(left),
            "allowedActions": actions,
            "feedback": "Попробуем ещё одну через 3 секунды"
            if current and current["retry"] is not None
            else "",
        }

    def _hint_targets(self) -> list[View]:
        targets = []
        for p in self.players:
            if p not in self.online:
                continue
            current = next((c for c in self.cells if c["owner"] == p and not c["opened"]), None)
            if current and current["retry"] is None and len(current["disabled"]) < 2:
                targets.append(current)
        return targets

    def act(self, p: str, a: Action, t: float) -> None:
        """Проверяет владельца, номер задачи и доступность ответа."""
        require(self.stage == "active", "STALE_PHASE")
        require(p in self.players and p in self.online, "FORBIDDEN")
        own = [c for c in self.cells if c["owner"] == p and not c["opened"]]
        if a.action == "send_hint":
            require(not own)
            targets = self._hint_targets()
            require(targets, "NO_HINT")
            cell = self.rng.choice(targets)
            choices = [
                o["id"]
                for o in cell["puzzle"]["options"]
                if o["id"] != cell["answer"] and o["id"] not in cell["disabled"]
            ]
            cell["disabled"].append(self.rng.choice(choices))
        else:
            require(a.action == "submit_answer" and own)
            cell = own[0]
            require(a.puzzleId == cell["puzzle"]["id"], "STALE_TASK")
            require(
                cell["retry"] is None
                and a.optionId not in cell["disabled"]
                and a.optionId in [o["id"] for o in cell["puzzle"]["options"]]
            )
            if a.optionId == cell["answer"]:
                cell["opened"] = True
            else:
                cell["retry"] = t + 3
        self._refresh()
        if all(c["opened"] for c in self.cells):
            self.score += 1
            self._reveal(t)

    def _reveal(self, t: float) -> None:
        self.board["success"] = all(c["opened"] for c in self.cells)
        super()._reveal(t)
        self._refresh()
