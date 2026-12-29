"""Contract tests for Ingestion /health and the shared error shape (task T012)."""

from fastapi.testclient import TestClient

from ingestion.main import create_app


def test_health_returns_ok(tmp_path) -> None:
    """GET /health answers {"status": "ok"}."""
    client = TestClient(create_app(db_path=tmp_path / "t.db"))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_route_uses_problem_shape(tmp_path) -> None:
    """Errors use the shared Problem shape {message, details}."""
    client = TestClient(create_app(db_path=tmp_path / "t.db"))
    response = client.get("/no-such-route")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"message", "details"}
    assert isinstance(body["message"], str) and body["message"]
