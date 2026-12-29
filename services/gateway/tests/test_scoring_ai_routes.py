"""Tests for the gateway Scoring and AI routes (spec 3 task T046; contracts/gateway.md)."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx
from fastapi import Response
from fastapi.testclient import TestClient

from gateway.main import create_app
from gateway.routes import JUDGE_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS

INGESTION = "http://ingestion.test"
ANALYTICS = "http://analytics.test"
AI = "http://ai.test"


def _client() -> TestClient:
    """Build a gateway client pointing at fake backends."""
    return TestClient(create_app(ingestion_url=INGESTION, analytics_url=ANALYTICS, ai_url=AI))


@respx.mock
def test_scoring_forwarded_to_analytics() -> None:
    """GET /api/metrics/scoring reaches Analytics with its query string, unchanged."""
    body = {"has_data": True, "judge": {"available": False}}
    route = respx.get(f"{ANALYTICS}/metrics/scoring").mock(
        return_value=httpx.Response(200, json=body))
    response = _client().get("/api/metrics/scoring", params={"version_mode": "all"})
    assert response.json() == body
    assert route.calls.last.request.url.params["version_mode"] == "all"


@respx.mock
def test_ai_status_forwarded_to_ai() -> None:
    """GET /api/ai/status reaches the AI service unchanged."""
    body = {"ai_enabled": False, "message": "AI scoring is off. Add a Claude key to turn it on."}
    respx.get(f"{AI}/ai/status").mock(return_value=httpx.Response(200, json=body))
    assert _client().get("/api/ai/status").json() == body


@respx.mock
def test_judge_run_forwarded_as_post_and_409_passed_through() -> None:
    """POST /api/ai/judge-runs reaches the AI service; its 409 Problem comes back unchanged."""
    problem = {"message": "AI scoring is off. Add a Claude key to turn it on.", "details": None}
    route = respx.post(f"{AI}/ai/judge-runs").mock(return_value=httpx.Response(409, json=problem))
    response = _client().post("/api/ai/judge-runs")
    assert response.status_code == 409
    assert response.json() == problem
    assert route.called


@respx.mock
@pytest.mark.parametrize(("method", "path", "target"), [
    ("get", "/api/ai/status", f"{AI}/ai/status"),
    ("post", "/api/ai/judge-runs", f"{AI}/ai/judge-runs"),
])
def test_ai_down_is_502_naming_ai(method, path, target) -> None:
    """When the AI service cannot be reached the gateway answers 502 naming AI."""
    getattr(respx, method)(target).mock(side_effect=httpx.ConnectError("refused"))
    response = getattr(_client(), method)(path)
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "AI"}


@respx.mock
def test_scoring_analytics_down_is_502() -> None:
    """When Analytics cannot be reached the scoring route answers 502 naming Analytics."""
    respx.get(f"{ANALYTICS}/metrics/scoring").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/api/metrics/scoring", params={"version_mode": "latest"})
    assert response.json()["details"] == {"service": "Analytics"}


@pytest.mark.parametrize(("method", "path", "target", "timeout", "service"), [
    ("get", "/api/metrics/scoring", f"{ANALYTICS}/metrics/scoring", READ_TIMEOUT_SECONDS, "Analytics"),
    ("get", "/api/ai/status", f"{AI}/ai/status", READ_TIMEOUT_SECONDS, "AI"),
    ("post", "/api/ai/judge-runs", f"{AI}/ai/judge-runs", JUDGE_TIMEOUT_SECONDS, "AI"),
])
def test_timeouts(method, path, target, timeout, service) -> None:
    """Reads use 10 s; the judge run uses 240 s."""
    fake = AsyncMock(return_value=Response(content=b"{}", media_type="application/json"))
    with patch("gateway.routes.forward", fake):
        getattr(_client(), method)(path)
    _, got_target, got_timeout, got_service = fake.await_args.args
    assert (got_target, got_timeout, got_service) == (target, timeout, service)
    assert JUDGE_TIMEOUT_SECONDS == 240
