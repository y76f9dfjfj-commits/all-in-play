from math import ceil
from pathlib import Path

from pydantic import BaseModel, Field, TypeAdapter

from .base import Action, GameSession, require


class PhotoCard(BaseModel):
    """Фотография и проверенные области последовательного раскрытия."""

    file: str = Field(pattern=r"^[a-f0-9]{12}\.jpg$")
    answer: str
    distractors: list[str] = Field(min_length=5)
    cropStages: list[tuple[float, float, float]] = Field(min_length=4, max_length=4)
    width: int = Field(ge=600)
    height: int = Field(ge=600)
    source: str
    licence: str


PHOTOS = TypeAdapter(list[PhotoCard]).validate_json(
    (Path(__file__).parents[1] / "content/photo.json").read_text()
)
if len({p.file for p in PHOTOS}) < 24:
    raise ValueError("Недостаточно фотографий")
for card in PHOTOS:
    if (
        not (Path(__file__).parents[2] / "frontend/public/photos" / card.file).is_file()
        or len(set(card.distractors + [card.answer])) != 6
    ):
        raise ValueError(card.file)
    for (x, y, z), size in zip(card.cropStages, (0.2, 0.4, 0.7, 1), strict=True):
        if z != size or not 0 <= x <= 1 - z or not 0 <= y <= 1 - z:
            raise ValueError(card.file)


class Photo(GameSession):
    """Подсчёт очков только после фиксации всех ответов."""

    total = 8

    def _start(self, t: float) -> None:
        if self.number == 1:
            self.photos = self.rng.sample(PHOTOS, 8)
        self.maximum = 32 * self.n
        self.target = ceil(self.maximum * 0.6)
        self.card = self.photos[self.number - 1]
        options = [self.card.answer] + self.rng.sample(self.card.distractors, 3 + self.level)
        for v in self.views.values():
            v.update(options=self.rng.sample(options, len(options)), selected="", confidence="")
        self.board.update(file=self.card.file, w=self.card.width, h=self.card.height)
        self._crop(0, t)

    def _crop(self, index: int, t: float) -> None:
        self.board.update(crop=self.card.cropStages[index], frame=index)
        self._set("active", t + 5 - self.pace)

    def act(self, p: str, a: Action, t: float) -> None:
        """Закрепляет текущий масштаб без разглашения очков."""
        require(self.stage == "active")
        v = self.views[p]
        if a.action == "photo_confidence":
            require(p in self.ready and a.value in ("Уверен", "Сомневаюсь"))
            v["confidence"] = a.value
            return
        require(p not in self.ready)
        if a.action == "photo_choose":
            require(a.value in v["options"])
            v["selected"] = a.value
        else:
            require(a.action == "photo_lock" and v["selected"])
            v["locked"] = self.board["frame"]
            self._confirm(p, t)

    def _reveal(self, t: float) -> None:
        if len(self.ready) < self.n and self.board["frame"] < 3:
            self._crop(self.board["frame"] + 1, t)
            return
        for p, v in self.views.items():
            if v["selected"] == self.card.answer:
                pts = 4 - v.get("locked", 3)
                self.score += pts
                self.points[p] += pts
        self.board.update(answer=self.card.answer, crop=self.card.cropStages[3])
        super()._reveal(t)
