"""Contract tests for GET /metrics/agents (spec 3 task T021; contracts/analytics.md)."""

import httpx
import respx
from conftest import AGENTS, scoring_calls, scoring_conversations
from fastapi.testclient import TestClient

from analytics.main import create_app

INGESTION = "http://ingestion.test"
VIEW_KEYS = {"version_mode", "has_data", "empty_message", "agents_file_loaded", "note",
             "groups", "rows", "caption"}
LOCATIONS = [{"location_id": "loc_01", "name": "Northside", "timezone": "America/New_York"}]


def _client() -> TestClient:
    """Build an Analytics client pointing at a fake Ingestion."""
    return TestClient(create_app(ingestion_url=INGESTION))


def _mock(calls: list[dict], conversations: list[dict], agents: list[dict]) -> None:
    """Make the fake Ingestion return the given data."""
    respx.get(f"{INGESTION}/call-versions").mock(return_value=httpx.Response(200, json=calls))
    respx.get(f"{INGESTION}/conversations").mock(
        return_value=httpx.Response(200, json=conversations))
    respx.get(f"{INGESTION}/agents").mock(return_value=httpx.Response(200, json=agents))
    respx.get(f"{INGESTION}/locations").mock(return_value=httpx.Response(200, json=LOCATIONS))


@respx.mock
def test_agents_shape() -> None:
    """A 200 response carries every AgentsView field; rates carry confidence."""
    _mock(scoring_calls(), scoring_conversations(), AGENTS)
    response = _client().get("/metrics/agents", params={"version_mode": "latest"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == VIEW_KEYS
    assert body["has_data"] is True
    assert body["agents_file_loaded"] is True
    assert [g["label"] for g in body["groups"]] == ["Human agents", "AI agents", "Type unknown"]
    rate = body["groups"][0]["booking_rate"]
    assert rate["denominator_label"] == "answered calls"
    assert rate["confidence"]["level"] == "Low"
    assert rate["confidence"]["reason"] == "Low: based on 5 calls"
    assert body["rows"][0]["locations"] == ["Northside"]


@respx.mock
def test_no_calls_gives_empty_state() -> None:
    """With no calls loaded the view is empty with a plain message."""
    _mock([], [], [])
    body = _client().get("/metrics/agents", params={"version_mode": "all"}).json()
    assert body["has_data"] is False
    assert body["empty_message"] == "No calls loaded yet. Upload a calls file to see agents."
    assert body["groups"] == [] and body["rows"] == []


def test_bad_version_mode_is_422_problem() -> None:
    """An unknown version_mode is rejected with the shared error shape."""
    response = _client().get("/metrics/agents", params={"version_mode": "newest"})
    assert response.status_code == 422
    assert "message" in response.json()


@respx.mock
def test_ingestion_down_is_502_problem() -> None:
    """When Ingestion cannot be reached the route answers 502 naming the service."""
    respx.get(url__startswith=INGESTION).mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/metrics/agents", params={"version_mode": "latest"})
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Ingestion"}
