"""Gateway route for AI call summaries (spec 4 task T055; contracts/gateway.md)."""

from unittest.mock import AsyncMock, patch

import httpx
import respx
from fastapi import Response
from fastapi.testclient import TestClient

from gateway.main import create_app
from gateway.routes import AI_FEATURE_TIMEOUT_SECONDS

AI = "http://ai.test"


def _client() -> TestClient:
    """Build a gateway client pointing at fake backends."""
    return TestClient(create_app(ingestion_url="http://i.test", analytics_url="http://a.test",
                                 ai_url=AI))


@respx.mock
def test_body_and_status_pass_through() -> None:
    """POST /api/ai/call-summaries forwards the body and returns the answer unchanged."""
    problem = {"message": "No conversation data for this call.", "details": None}
    route = respx.post(f"{AI}/ai/call-summaries").mock(
        return_value=httpx.Response(404, json=problem))
    response = _client().post("/api/ai/call-summaries", json={"call_id": "c_1"})
    assert (response.status_code, response.json()) == (404, problem)
    assert route.calls.last.request.content == b'{"call_id":"c_1"}'


@respx.mock
def test_ai_down_is_502() -> None:
    """AI unreachable: 502 naming AI."""
    respx.post(f"{AI}/ai/call-summaries").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().post("/api/ai/call-summaries", json={})
    assert (response.status_code, response.json()["details"]) == (502, {"service": "AI"})


def test_timeout_is_60_seconds() -> None:
    """Summaries use the 60-second AI feature timeout."""
    fake = AsyncMock(return_value=Response(content=b"{}", media_type="application/json"))
    with patch("gateway.routes.forward", fake):
        _client().post("/api/ai/call-summaries", json={})
    _, target, timeout, service = fake.await_args.args
    assert (target, timeout, service) == (f"{AI}/ai/call-summaries",
                                          AI_FEATURE_TIMEOUT_SECONDS, "AI")
