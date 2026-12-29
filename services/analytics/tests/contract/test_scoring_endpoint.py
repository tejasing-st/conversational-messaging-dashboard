"""Contract tests for GET /metrics/scoring and GET /scoring/judge-sample (spec 3 task T041)."""

import httpx
import respx
from conftest import AGENTS, scoring_calls, scoring_conversations
from fastapi.testclient import TestClient

from analytics.main import create_app

INGESTION = "http://ingestion.test"
AI = "http://ai.test"
VIEW_KEYS = {"version_mode", "has_data", "empty_message", "conversations_loaded", "rules_text",
             "summaries", "caption", "judge"}
SUMMARY = {
    "ai_enabled": True, "has_run": True, "sample_size": 2, "judge_spend_usd": 0.01,
    "judge_limit_usd": 15.0, "message": None,
    "verdicts": [
        {"call_id": "h1", "updated_at": "2026-10-12T22:06:37Z", "rule_band": "Good",
         "status": "scored", "judge_band": "Good", "reason": "All steps."},
        {"call_id": "h2", "updated_at": "2026-10-12T22:06:37Z", "rule_band": "OK",
         "status": "scored", "judge_band": "Poor", "reason": "No booking offered."},
    ],
}


def _client() -> TestClient:
    """Build an Analytics client pointing at fake Ingestion and AI services."""
    return TestClient(create_app(ingestion_url=INGESTION, ai_url=AI))


def _mock_ingestion() -> None:
    """Make the fake Ingestion return the spec 3 fixtures."""
    respx.get(f"{INGESTION}/call-versions").mock(
        return_value=httpx.Response(200, json=scoring_calls()))
    respx.get(f"{INGESTION}/conversations").mock(
        return_value=httpx.Response(200, json=scoring_conversations()))
    respx.get(f"{INGESTION}/agents").mock(return_value=httpx.Response(200, json=AGENTS))


@respx.mock
def test_scoring_shape_with_judge() -> None:
    """A 200 response carries every ScoringView field; agreement comes from the verdicts."""
    _mock_ingestion()
    respx.get(f"{AI}/ai/judge-summary").mock(return_value=httpx.Response(200, json=SUMMARY))
    response = _client().get("/metrics/scoring", params={"version_mode": "latest"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == VIEW_KEYS
    assert body["summaries"][0]["label"] == "All agents"
    assert body["summaries"][0]["not_answered"] == 2
    judge = body["judge"]
    assert judge["available"] is True
    assert (judge["agreement"]["numerator"], judge["agreement"]["denominator"]) == (1, 2)
    assert judge["agreement"]["confidence"]["level"] == "Low"
    assert judge["disagreements"][0]["call_id"] == "h2"


@respx.mock
def test_scoring_still_200_when_ai_down() -> None:
    """If the AI service cannot be reached the bands still show and the judge is unavailable."""
    _mock_ingestion()
    respx.get(f"{AI}/ai/judge-summary").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/metrics/scoring", params={"version_mode": "latest"})
    assert response.status_code == 200
    body = response.json()
    assert body["judge"]["available"] is False
    assert body["judge"]["message"]
    assert body["summaries"]


@respx.mock
def test_scoring_ai_server_error_is_unavailable() -> None:
    """A 5xx from the AI service is treated like unreachable."""
    _mock_ingestion()
    respx.get(f"{AI}/ai/judge-summary").mock(return_value=httpx.Response(500))
    body = _client().get("/metrics/scoring", params={"version_mode": "all"}).json()
    assert body["judge"]["available"] is False


def test_scoring_bad_version_mode_is_422() -> None:
    """An unknown version_mode is rejected with the shared error shape."""
    response = _client().get("/metrics/scoring", params={"version_mode": "x"})
    assert response.status_code == 422
    assert "message" in response.json()


@respx.mock
def test_scoring_ingestion_down_is_502() -> None:
    """When Ingestion cannot be reached the route answers 502 naming the service."""
    respx.get(url__startswith=INGESTION).mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/metrics/scoring", params={"version_mode": "latest"})
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Ingestion"}


@respx.mock
def test_judge_sample_endpoint() -> None:
    """GET /scoring/judge-sample returns JudgeSampleItem rows for the latest versions."""
    _mock_ingestion()
    response = _client().get("/scoring/judge-sample")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 8
    assert set(body[0]) == {"call_id", "updated_at", "rule_band", "agent_type"}


@respx.mock
def test_judge_sample_ingestion_down_is_502() -> None:
    """The sample route also answers 502 when Ingestion is down."""
    respx.get(url__startswith=INGESTION).mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/scoring/judge-sample")
    assert response.status_code == 502
