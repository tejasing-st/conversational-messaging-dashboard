"""API tests for the AI service (spec 3 task T045; contracts/ai.md)."""

import httpx
import respx
from fakes import FakeModelClient
from fastapi.testclient import TestClient

from ai.config import Settings
from ai.main import create_app
from ai.model_client import ClaudeUnavailable

ANALYTICS = "http://analytics.test"
INGESTION = "http://ingestion.test"
KEY = "sk-ant-test-secret-value"
UPDATED = "2026-10-12T22:06:37Z"
SAMPLE = [{"call_id": "c1", "updated_at": UPDATED, "rule_band": "OK", "agent_type": "ai"}]
CALLS = [{"call_id": "c1", "answered": True, "outcome": "booked", "agent_id": "agt_25",
          "duration_seconds": 200, "marketing_channel": "social", "updated_at": UPDATED}]
CONVS = [{"call_id": "c1", "steps": ["greeting"], "objection_raised": False, "transcript": "Hi."}]


def _client(tmp_path, key: str | None = KEY, model=None) -> TestClient:
    """Build an AI service client with a fake model and test settings."""
    settings = Settings(api_key=key, model="claude-sonnet-5-6", analytics_url=ANALYTICS,
                        ingestion_url=INGESTION, db_path=tmp_path / "ai.db", spend_offset_usd=1.5)
    return TestClient(create_app(settings=settings, model_client=model or FakeModelClient()))


def _mock_backends() -> None:
    """Make the fake Analytics and Ingestion return the one-call sample."""
    respx.get(f"{ANALYTICS}/scoring/judge-sample").mock(return_value=httpx.Response(200, json=SAMPLE))
    respx.get(f"{INGESTION}/call-versions").mock(return_value=httpx.Response(200, json=CALLS))
    respx.get(f"{INGESTION}/conversations").mock(return_value=httpx.Response(200, json=CONVS))


def test_status_with_key_never_shows_it(tmp_path) -> None:
    """GET /ai/status reports AI on, the model and spend; the key is never in the body."""
    response = _client(tmp_path).get("/ai/status")
    assert response.status_code == 200
    body = response.json()
    assert body["ai_enabled"] is True
    assert body["model"] == "claude-sonnet-5-6"
    assert body["judge_spend_usd"] == 0
    assert body["judge_limit_usd"] == 15
    assert body["total_spend_usd"] == 1.5
    assert body["project_cap_usd"] == 250
    assert body["limit_reached"] is False
    assert KEY not in response.text


def test_status_without_key(tmp_path) -> None:
    """With no key the status says AI is off."""
    body = _client(tmp_path, key=None).get("/ai/status").json()
    assert body["ai_enabled"] is False
    assert body["message"] == "AI scoring is off. Add a Claude key to turn it on."


@respx.mock
def test_judge_run_then_summary_then_cost_log(tmp_path) -> None:
    """POST /ai/judge-runs scores the sample; summary and cost log show it; a repeat is free."""
    _mock_backends()
    client = _client(tmp_path)
    first = client.post("/ai/judge-runs")
    assert first.status_code == 200
    assert first.json()["scored_now"] == 1
    assert first.json()["run_cost_usd"] > 0
    again = client.post("/ai/judge-runs").json()
    assert (again["scored_now"], again["skipped_cached"], again["run_cost_usd"]) == (0, 1, 0)
    summary = client.get("/ai/judge-summary").json()
    assert summary["has_run"] is True
    assert summary["verdicts"][0]["judge_band"] == "Good"
    assert summary["verdicts"][0]["rule_band"] == "OK"
    log = client.get("/ai/cost-log").json()
    assert len(log) == 1
    assert log[0]["purpose"] == "judge"
    assert log[0]["model"] == "claude-sonnet-5-6"
    assert KEY not in first.text + summary.__repr__() + str(log)


def test_judge_run_without_key_is_409(tmp_path) -> None:
    """No key → 409 Problem with the plain message."""
    response = _client(tmp_path, key=None).post("/ai/judge-runs")
    assert response.status_code == 409
    assert response.json()["message"] == "AI scoring is off. Add a Claude key to turn it on."


@respx.mock
def test_analytics_down_is_502(tmp_path) -> None:
    """If Analytics cannot be reached the run answers 502 naming it."""
    respx.get(f"{ANALYTICS}/scoring/judge-sample").mock(side_effect=httpx.ConnectError("x"))
    response = _client(tmp_path).post("/ai/judge-runs")
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Analytics"}


@respx.mock
def test_ingestion_down_is_502(tmp_path) -> None:
    """If Ingestion cannot be reached the run answers 502 naming it."""
    respx.get(f"{ANALYTICS}/scoring/judge-sample").mock(return_value=httpx.Response(200, json=SAMPLE))
    respx.get(url__startswith=INGESTION).mock(side_effect=httpx.ConnectError("x"))
    response = _client(tmp_path).post("/ai/judge-runs")
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Ingestion"}


@respx.mock
def test_claude_down_is_502(tmp_path) -> None:
    """If Claude cannot be reached the run answers 502 naming Claude."""
    _mock_backends()

    def boom(_s, _p):
        """Fake model call that fails to reach Claude."""
        raise ClaudeUnavailable("down")

    response = _client(tmp_path, model=FakeModelClient(boom)).post("/ai/judge-runs")
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Claude"}


@respx.mock
def test_summary_analytics_down_is_502(tmp_path) -> None:
    """judge-summary also answers 502 when Analytics cannot be reached."""
    respx.get(f"{ANALYTICS}/scoring/judge-sample").mock(side_effect=httpx.ConnectError("x"))
    response = _client(tmp_path).get("/ai/judge-summary")
    assert response.status_code == 502
