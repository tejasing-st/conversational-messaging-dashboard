"""Tests for the gateway history route GET /api/calls/{call_id}/history (T064)."""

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
def test_history_is_forwarded_to_analytics() -> None:
    """The call ID reaches Analytics and its JSON comes back unchanged."""
    body = {"call_id": "c_000113", "versions": []}
    respx.get(f"{ANALYTICS}/calls/c_000113/history").mock(
        return_value=httpx.Response(200, json=body)
    )
    response = _client().get("/api/calls/c_000113/history")
    assert response.status_code == 200
    assert response.json() == body


@respx.mock
def test_not_found_passes_through() -> None:
    """An Analytics 404 Problem reaches the UI unchanged."""
    problem = {"message": "No call found with ID 'c_404'.", "details": None}
    respx.get(f"{ANALYTICS}/calls/c_404/history").mock(
        return_value=httpx.Response(404, json=problem)
    )
    response = _client().get("/api/calls/c_404/history")
    assert response.status_code == 404
    assert response.json() == problem


@respx.mock
def test_call_id_with_special_characters_is_encoded() -> None:
    """A call ID containing spaces or slashes is sent as one encoded path segment."""
    route = respx.get(url__regex=rf"{ANALYTICS}/calls/.+/history").mock(
        return_value=httpx.Response(200, json={"call_id": "a/b c", "versions": []})
    )
    response = _client().get("/api/calls/a%2Fb%20c/history")
    assert response.status_code == 200
    assert route.calls.last.request.url.raw_path == b"/calls/a%2Fb%20c/history"


@respx.mock
def test_analytics_down_returns_502() -> None:
    """If Analytics cannot be reached, the gateway answers 502 naming the service."""
    respx.get(f"{ANALYTICS}/calls/c_1/history").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/api/calls/c_1/history")
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Analytics"}
