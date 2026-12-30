import tempfile
from ipaddress import IPv4Address
from pathlib import Path

import uvicorn

from backend.config import Config
from backend.games.base import Settings
from backend.main import create_app


class Clock:
    """Управляемые часы только для локального E2E."""

    offset = 0.0

    def __call__(self) -> float:
        return self.offset


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        clock = Clock()
        app = create_app(
            Config(port=8766, lan_ip=IPv4Address("127.0.0.1"), db_path=Path(temp) / "test.db"),
            clock,
        )

        @app.post("/test/advance/{seconds}")
        async def advance(seconds: float) -> bool:
            """Переводит часы, оставляя обработку переходов ядру."""
            clock.offset += seconds
            return True

        @app.post("/test/reset")
        async def reset() -> bool:
            """Возвращает комнату и настройки в исходное состояние перед тестом."""
            room = app.state.room
            rev = room.rev
            room.__init__(Settings())
            room.rev = rev + 1
            clock.offset += 31  # обнуляет окно ограничения частоты входа
            return True

        uvicorn.run(app, host="127.0.0.1", port=8766, access_log=False)
