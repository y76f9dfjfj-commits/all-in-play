from pathlib import Path
from typing import ClassVar

from pydantic import TypeAdapter

from .base import View
from .news import Creative


class Creature(Creative):
    """Сборка четырёх совместимых векторных слоёв."""

    fields: ClassVar[dict[str, list[str]]] = TypeAdapter(dict[str, list[str]]).validate_json(
        (Path(__file__).parents[1] / "content/creature.json").read_text()
    )
    if len(fields) != 4 or any(len(set(items)) != 10 for items in fields.values()):
        raise ValueError("Неполный набор слоёв")
    prefix = "creature"
    times = (20, 16, 12)
    reactions = ("Прыжок", "Поклон", "Вертушка", "Снежинки")

    def _compose(self, d: dict[str, str]) -> View:
        name = self.rng.choice(
            ["Пухо", "Мурмо", "Шуршо", "Булко", "Жужу", "Обла"]
        ) + self.rng.choice(["звон", "лёт", "бум", "топ", "пых", "круть"])
        return {
            "title": name,
            "parts": [v.index(d[k]) for k, v in self.fields.items()],
            "scene": self.rng.randrange(4),
            "theme": self.number - 1,
        }
