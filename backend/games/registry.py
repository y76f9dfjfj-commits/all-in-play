from .base import GameDefinition
from .cipher import Cipher
from .clues import Clues
from .creature import Creature
from .factory import Factory
from .memory import Memory
from .news import News
from .photo import Photo
from .potion import Potion
from .quiz import Quiz
from .sync import Sync
from .treasure import Treasure
from .witnesses import Witnesses

GAMES = {
    "quiz": GameDefinition(
        "Волшебный новогодний квиз",
        "Три раунда о Гарри Поттере и новогодних фильмах. Финал — очки ×2.",
        "Совещайтесь и выбирайте одинаковый ответ. 15 вопросов, без штрафов.",
        Quiz,
    ),
    "clues": GameDefinition(
        "Угадай по подсказкам",
        "Обсудите личные подсказки и угадайте пять предметов вместе.",
        "Расскажи свои подсказки вслух и подтвердите одинаковый ответ. Две общие попытки.",
        Clues,
    ),
    "witnesses": GameDefinition(
        "Свидетели",
        "Запомните праздничные сценки и восстановите детали вместе.",
        "Смотри на ТВ, затем ответь на свои вопросы.",
        Witnesses,
    ),
    "cipher": GameDefinition(
        "Взлом шифра",
        "Откройте три замка, решая головоломки вместе.",
        "Реши свою задачу, затем помоги друзьям.",
        Cipher,
    ),
    "sync": GameDefinition(
        "Синхронизация",
        "Найдите единственный символ, который есть у всех.",
        "Сравните карточки вслух и подтвердите общий символ.",
        Sync,
    ),
    "news": GameDefinition(
        "Безумные новости",
        "Соберите вместе три невероятных выпуска новостей.",
        "Выбери фразу для каждой своей части выпуска.",
        News,
        False,
    ),
    "memory": GameDefinition(
        "Память команды",
        "Запомните картинки у своего номера. Затем восстановите поле вместе.",
        "Выбери свою клетку и картинку для неё.",
        Memory,
        False,
    ),
    "photo": GameDefinition(
        "Фотодетектив",
        "Узнайте предмет по фрагменту. Чем раньше, тем больше очков.",
        "Выбери вариант. Ответ можно менять до фиксации.",
        Photo,
        True,
    ),
    "creature": GameDefinition(
        "Собери чудовище",
        "Выберите детали вслепую и оживите нового друга.",
        "Подбери свои детали. Увидимся за ширмой!",
        Creature,
        False,
    ),
    "factory": GameDefinition(
        "Безумная фабрика",
        "Соберите игрушки и отправьте на склад.",
        "Подбирай детали по образцу своей станции.",
        Factory,
        False,
    ),
    "treasure": GameDefinition(
        "Охотники за сокровищами",
        "Исследуйте острова и соберите общий сундук.",
        "Открывай тайники и помогай соседним секторам.",
        Treasure,
        True,
    ),
    "potion": GameDefinition(
        "Лаборатория волшебников",
        "Наполните котлы по рецептам.",
        "Выбери котёл и добавь свой ингредиент.",
        Potion,
        False,
    ),
}
