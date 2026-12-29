"""Contract tests for GET /metrics/paths (spec 3 task T032; contracts/analytics.md)."""

import httpx
import pytest
import respx
from conftest import AGENTS, scoring_calls, scoring_conversations
from fastapi.testclient import TestClient

from analytics.main import create_app

INGESTION = "http://ingestion.test"
VIEW_KEYS = {"version_mode", "agent_type", "has_data", "empty_message", "conversations_loaded",
             "overall_booking_rate", "min_calls", "paths", "steps", "caption"}


def _client() -> TestClient:
    """Build an Analytics client pointing at a fake Ingestion."""
    return TestClient(create_app(ingestion_url=INGESTION))


def _mock() -> None:
    """Make the fake Ingestion return the spec 3 fixtures."""
    respx.get(f"{INGESTION}/call-versions").mock(
        return_value=httpx.Response(200, json=scoring_calls()))
    respx.get(f"{INGESTION}/conversations").mock(
        return_value=httpx.Response(200, json=scoring_conversations()))
    respx.get(f"{INGESTION}/agents").mock(return_value=httpx.Response(200, json=AGENTS))


@respx.mock
def test_paths_shape_defaults_to_all_agents() -> None:
    """A 200 response carries every PathsView field; agent_type defaults to all."""
    _mock()
    response = _client().get("/metrics/paths", params={"version_mode": "latest"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == VIEW_KEYS
    assert body["agent_type"] == "all"
    assert body["min_calls"] == 30
    assert body["overall_booking_rate"]["denominator"] == 9
    assert len(body["steps"]) == 8
    assert body["paths"][-1]["kind"] == "no_conversation"


@respx.mock
@pytest.mark.parametrize(("agent_type", "answered"), [("human", 5), ("ai", 3)])
def test_agent_type_values(agent_type: str, answered: int) -> None:
    """human and ai filter the calls counted."""
    _mock()
    body = _client().get("/metrics/paths", params={"version_mode": "latest",
                                                   "agent_type": agent_type}).json()
    assert body["agent_type"] == agent_type
    assert body["overall_booking_rate"]["denominator"] == answered


def test_bad_agent_type_is_422_problem() -> None:
    """An unknown agent_type is rejected with the shared error shape."""
    response = _client().get("/metrics/paths", params={"version_mode": "latest",
                                                       "agent_type": "robot"})
    assert response.status_code == 422
    assert "message" in response.json()


@respx.mock
def test_ingestion_down_is_502_problem() -> None:
    """When Ingestion cannot be reached the route answers 502 naming the service."""
    respx.get(url__startswith=INGESTION).mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/metrics/paths", params={"version_mode": "latest"})
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Ingestion"}
