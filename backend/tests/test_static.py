from ipaddress import IPv4Address
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Config
from backend.main import create_app


@pytest.mark.parametrize("folder", ["assets", "photos"], ids=["assets", "photos"])
@pytest.mark.parametrize("built", [False, True], ids=["without-build", "with-build"])
def test_static_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, folder: str, built: bool
) -> None:
    """Статика доступна после сборки, отсутствующие ресурсы возвращают 404."""
    monkeypatch.chdir(tmp_path)
    if built:
        directory = tmp_path / "frontend" / "dist" / folder
        directory.mkdir(parents=True)
        (directory / "sample.txt").write_text("static content", encoding="utf-8")
    app = create_app(Config(db_path=tmp_path / "test.db", lan_ip=IPv4Address("127.0.0.1")))
    client = TestClient(app)
    response = client.get(f"/{folder}/sample.txt")
    assert response.status_code == (200 if built else 404)
    if built:
        assert response.text == "static content"
    assert client.get(f"/{folder}/missing.txt").status_code == 404
    assert client.get("/assets/quiz.json").status_code == 404
