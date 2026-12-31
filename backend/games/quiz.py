import json
from pathlib import Path
from random import Random

from .base import Action, GameSession, Settings, View, require

CARDS: list[View] = json.loads(Path(__file__).with_suffix(".json").read_text())
TEAM_NAMES = {"owls": "🦉 Совы", "snowmen": "☃ Снеговики"}
# Связанные факты: вопрос или пояснение одной карточки раскрывает другую.
CONFLICTS = [
    {"hp-03", "hp-58", "hp-27"},
    {"hp-05", "hp-02", "hp-09", "hp-20", "hp-37", "hp-58"},
    {"hp-09", "hp-21", "hp-41"},
    {"hp-19", "hp-22"},
    {"hp-42", "hp-43"},
    {"hp-50", "hp-51"},
    {"hp-52", "hp-53"},
    {"ny-05", "ny-54", "ny-59"},
    {"ny-15", "ny-16"},
    {"ny-16", "ny-57"},
    {"ny-17", "ny-19"},
    {"ny-20", "ny-60"},
    {"ny-22", "ny-23"},
    {"ny-24", "ny-25"},
    {"ny-31", "ny-32", "ny-33", "ny-34", "ny-35", "ny-36"},
    {"ny-48", "ny-49"},
]


def compatible(cards: list[View], card: View) -> bool:
    """Исключает связанные факты из одной партии."""
    ids = {c["id"] for c in cards}
    return not any(card["id"] in group and ids & group for group in CONFLICTS)


def make_packs(rng: Random) -> list[list[View]]:
    """Раскладывает весь пул на восемь партий без повторов и подсказок."""
    # Перезапуск раскладки позволяет не повторять вопросы из-за конфликтного остатка.
    for _ in range(10000):
        remaining = list(CARDS)
        rng.shuffle(remaining)
        packs: list[list[View]] = []
        for batch in range(8):
            chosen: list[View] = []
            topics = ["potter"] * 5 + ["newyear"] * 5
            final = ["potter"] * (3 if batch % 2 == 0 else 2)
            final += ["newyear"] * (5 - len(final))
            rng.shuffle(final)
            for topic in topics + final:
                card = next(
                    (c for c in remaining if c["topic"] == topic and compatible(chosen, c)), None
                )
                if card is None:
                    break
                chosen.append(card)
                remaining.remove(card)
            if len(chosen) != 15:
                break
            packs.append(chosen)
        if len(packs) == 8:
            return packs
    raise ValueError("Не удалось разложить вопросы без взаимных подсказок")


class Quiz(GameSession):
    """Пятнадцать вопросов с одновременным согласованием командных ответов."""

    total = 15
    reveal_time = 7

    def __init__(self, players: list[str], settings: Settings, seed: int, rotation: int = 0):
        self.cards = make_packs(Random(seed))[0]
        self.teams = {
            p: "owls" if len(players) < 4 or i < 2 else "snowmen" for i, p in enumerate(players)
        }
        self.scores = dict.fromkeys(set(self.teams.values()), 0)
        self.absent: dict[str, float] = {}
        self.online = set(players)
        super().__init__(players, settings, seed, rotation)
        self.maximum = self.target = 20 * len(self.scores)

    def configure(self, cards: list[View], teams: dict[str, str]) -> None:
        """Устанавливает согласованный состав и следующую неповторяющуюся партию."""
        self.cards = cards
        self.teams = teams.copy()
        self.scores = dict.fromkeys(set(teams.values()), 0)
        self._start(0)

    def _start(self, t: float) -> None:
        self.card = self.cards[self.number - 1]
        self.selected: dict[str, str] = {}
        self.answers: dict[str, str] = {}
        self.board = {}
        self._set("active", t + [45, 30, 20][self.pace])

    def availability(self, online: set[str], t: float) -> None:
        """Отсчитывает отсутствие в активных секундах, включая время до паузы."""
        self.online = online
        for p in self.players:
            if p in online:
                self.absent.pop(p, None)
            else:
                self.absent.setdefault(p, t)

    def _accept(self, t: float) -> None:
        for team in self.scores:
            if team in self.answers:
                continue
            members = [
                p
                for p in self.players
                if self.teams[p] == team and not (p in self.absent and t - self.absent[p] > 15)
            ]
            if members and all(p in self.selected for p in members):
                choices = {self.selected[p] for p in members}
                if len(choices) == 1:
                    self.answers[team] = choices.pop()
                    self.board["change"] = self.board.get("change", 0) + 1

    def advance(self, t: float) -> None:
        """Фиксирует согласие, затем раскрывает вопрос на границе таймера."""
        if not self.done and self.stage == "active":
            self._accept(min(t, self.deadline))
            if len(self.answers) == len(self.scores):
                self._reveal(min(t, self.deadline))
        super().advance(t)

    def act(self, p: str, a: Action, t: float) -> None:
        """Принимает только актуальный выбор участника незавершившей команды."""
        require(self.stage == "active" and t < self.deadline, "STALE_PHASE")
        require(p in self.players and p in self.online, "FORBIDDEN")
        require(a.action == "select_answer")
        require(a.questionId == self.card["id"], "STALE_TASK")
        require(a.optionId in ("0", "1", "2", "3") and self.teams[p] not in self.answers)
        self.selected[p] = a.optionId
        self.advance(t)

    def _reveal(self, t: float) -> None:
        for team, answer in self.answers.items():
            if answer == str(self.card["correct"]):
                self.scores[team] += 2 if self.number > 10 else 1
        self.score = sum(self.scores.values())
        super()._reveal(t)

    def public(self) -> View:
        """Скрывает правильный ответ и выбор команд до раскрытия."""
        view = dict(
            super().public(),
            round=(self.number - 1) // 5 + 1,
            questionIndex=(self.number - 1) % 5 + 1,
            deadline=self.deadline,
            questionId=self.card["id"],
            question=self.card["question"],
            options=self.card["options"],
            teams=self.teams.copy(),
            teamReady={team: team in self.answers for team in self.scores},
            scores=self.scores.copy(),
        )
        if self.stage == "reveal":
            view.update(
                correct=self.card["correct"],
                explanation=self.card["explanation"],
                teamAnswers=self.answers.copy(),
            )
        return view

    def private(self, p: str) -> View:
        """Показывает выбор только своей команды; в кооперативе видны оба напарника."""
        partners = {
            other: self.selected.get(other)
            for other in self.players
            if other != p and self.teams[other] == self.teams[p]
        }
        return {
            "team": self.teams[p],
            "selectedId": self.selected.get(p),
            "partnerSelectedId": next(iter(partners.values()), None),
            "partnerSelections": partners,
            "allowedActions": ["select_answer"]
            if self.stage == "active" and self.teams[p] not in self.answers
            else [],
        }

    def result(self) -> View:
        """Сохраняет командный счёт и признаёт ничью без дополнительного вопроса."""
        winner = max(self.scores, key=lambda team: self.scores[team])
        if len(self.scores) == 1:
            title = f"{TEAM_NAMES[winner]} · {self.scores[winner]} из 20"
        elif len(set(self.scores.values())) == 1:
            title = "Победила дружба"
        else:
            title = f"Победили {TEAM_NAMES[winner]}"
        return dict(super().result(), scores=self.scores.copy(), title=title)
