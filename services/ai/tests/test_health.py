"""Smoke test for the AI service app."""

from fastapi.testclient import TestClient

from ai.main import create_app


def test_health_reports_ok() -> None:
    """The health endpoint answers ok."""
    client = TestClient(create_app())
    assert client.get("/health").json() == {"status": "ok"}
