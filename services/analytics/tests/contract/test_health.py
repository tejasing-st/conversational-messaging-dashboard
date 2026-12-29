"""Contract tests for Analytics /health and the shared error shape (task T012)."""

from fastapi.testclient import TestClient

from analytics.main import create_app


def test_health_returns_ok() -> None:
    """GET /health answers {"status": "ok"}."""
    client = TestClient(create_app(ingestion_url="http://ingestion.test"))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_route_uses_problem_shape() -> None:
    """Errors use the shared Problem shape {message, details}."""
    client = TestClient(create_app(ingestion_url="http://ingestion.test"))
    response = client.get("/no-such-route")
    assert response.status_code == 404
    assert set(response.json()) == {"message", "details"}
