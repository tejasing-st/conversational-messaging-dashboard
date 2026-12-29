"""Tests for the gateway metrics route GET /api/metrics/summary (T046)."""

import httpx
import respx
from fastapi.testclient import TestClient

from gateway.main import create_app

INGESTION = "http://ingestion.test"
ANALYTICS = "http://analytics.test"


def _client() -> TestClient:
    """Build a gateway client pointing at fake backends."""
    return TestClient(create_app(ingestion_url=INGESTION, analytics_url=ANALYTICS))


@respx.mock
def test_metrics_are_forwarded_to_analytics() -> None:
    """The query string reaches Analytics and its JSON comes back unchanged."""
    body = {"version_mode": "latest", "has_data": False, "total_calls": 0}
    route = respx.get(f"{ANALYTICS}/metrics/summary").mock(
        return_value=httpx.Response(200, json=body)
    )
    response = _client().get("/api/metrics/summary", params={"version_mode": "latest"})
    assert response.status_code == 200
    assert response.json() == body
    assert route.calls.last.request.url.params["version_mode"] == "latest"


@respx.mock
def test_analytics_down_returns_502_naming_analytics() -> None:
    """If Analytics cannot be reached, the gateway answers 502 naming the service."""
    respx.get(f"{ANALYTICS}/metrics/summary").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/api/metrics/summary", params={"version_mode": "latest"})
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Analytics"}
