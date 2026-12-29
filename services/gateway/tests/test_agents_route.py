"""Tests for the gateway agents route GET /api/metrics/agents (spec 3, T022)."""

from unittest.mock import AsyncMock, patch

import httpx
import respx
from fastapi import Response
from fastapi.testclient import TestClient

from gateway.main import create_app
from gateway.routes import READ_TIMEOUT_SECONDS

INGESTION = "http://ingestion.test"
ANALYTICS = "http://analytics.test"


def _client() -> TestClient:
    """Build a gateway client pointing at fake backends."""
    return TestClient(create_app(ingestion_url=INGESTION, analytics_url=ANALYTICS))


@respx.mock
def test_agents_is_forwarded_to_analytics_unchanged() -> None:
    """The query string reaches Analytics /metrics/agents and its JSON comes back unchanged."""
    body = {"version_mode": "all", "has_data": False, "rows": []}
    route = respx.get(f"{ANALYTICS}/metrics/agents").mock(
        return_value=httpx.Response(200, json=body)
    )
    response = _client().get("/api/metrics/agents", params={"version_mode": "all"})
    assert response.status_code == 200
    assert response.json() == body
    assert route.calls.last.request.url.params["version_mode"] == "all"


@respx.mock
def test_agents_422_is_passed_through() -> None:
    """A 422 Problem from Analytics reaches the UI unchanged."""
    problem = {"message": "Invalid version_mode", "details": None}
    respx.get(f"{ANALYTICS}/metrics/agents").mock(return_value=httpx.Response(422, json=problem))
    response = _client().get("/api/metrics/agents", params={"version_mode": "newest"})
    assert response.status_code == 422
    assert response.json() == problem


@respx.mock
def test_analytics_down_returns_502_naming_analytics() -> None:
    """If Analytics cannot be reached, the gateway answers 502 naming the service."""
    respx.get(f"{ANALYTICS}/metrics/agents").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/api/metrics/agents", params={"version_mode": "latest"})
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Analytics"}


def test_agents_uses_the_read_timeout() -> None:
    """The agents route forwards with the 10-second read timeout."""
    fake = AsyncMock(return_value=Response(content=b"{}", media_type="application/json"))
    with patch("gateway.routes.forward", fake):
        _client().get("/api/metrics/agents", params={"version_mode": "latest"})
    _, target, timeout, service = fake.await_args.args
    assert target == f"{ANALYTICS}/metrics/agents"
    assert timeout == READ_TIMEOUT_SECONDS == 10
    assert service == "Analytics"
