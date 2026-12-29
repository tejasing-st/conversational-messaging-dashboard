"""Smoke test for the AI service app."""

from fastapi.testclient import TestClient

from ai.config import Settings
from ai.main import create_app


def test_health_reports_ok(tmp_path) -> None:
    """The health endpoint answers ok.

    Uses its own database and no key: create_app() with no settings would open the real
    services/ai/data/ai.db and read the real .env, which a test must never touch.
    """
    client = TestClient(create_app(Settings(api_key=None, db_path=tmp_path / "ai.db")))
    assert client.get("/health").json() == {"status": "ok"}
