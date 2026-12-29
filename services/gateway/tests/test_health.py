"""Tests for the gateway /api/health route and error shape (task T012)."""

import httpx
import respx
from fastapi.testclient import TestClient

from gateway.main import create_app

INGESTION = "http://ingestion.test"
ANALYTICS = "http://analytics.test"
AI = "http://ai.test"


def _client() -> TestClient:
    """Build a gateway test client pointing at fake backend URLs."""
    return TestClient(create_app(ingestion_url=INGESTION, analytics_url=ANALYTICS, ai_url=AI))


@respx.mock
def test_health_reports_each_backend() -> None:
    """GET /api/health reports the gateway and each backend service."""
    respx.get(f"{INGESTION}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{ANALYTICS}/health").mock(side_effect=httpx.ConnectError("down"))
    respx.get(f"{AI}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    response = _client().get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "services": {"ingestion": "ok", "analytics": "unavailable", "ai": "ok"},
    }


def test_unknown_route_uses_problem_shape() -> None:
    """Errors use the shared Problem shape {message, details}."""
    response = _client().get("/api/no-such-route")
    assert response.status_code == 404
    assert set(response.json()) == {"message", "details"}
