"""Gateway route for AI takeaways (spec 4 task T046; contracts/gateway.md)."""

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
    """POST /api/ai/takeaways forwards the body and returns the answer unchanged."""
    route = respx.post(f"{AI}/ai/takeaways").mock(
        return_value=httpx.Response(409, json={"message": "off", "details": None}))
    response = _client().post("/api/ai/takeaways", json={"page": "spend", "version_mode": "all"})
    assert (response.status_code, response.json()["message"]) == (409, "off")
    assert route.calls.last.request.content == b'{"page":"spend","version_mode":"all"}'


@respx.mock
def test_ai_down_is_502() -> None:
    """AI unreachable: 502 naming AI."""
    respx.post(f"{AI}/ai/takeaways").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().post("/api/ai/takeaways", json={})
    assert (response.status_code, response.json()["details"]) == (502, {"service": "AI"})


def test_timeout_is_60_seconds() -> None:
    """Takeaways use the 60-second AI feature timeout."""
    fake = AsyncMock(return_value=Response(content=b"{}", media_type="application/json"))
    with patch("gateway.routes.forward", fake):
        _client().post("/api/ai/takeaways", json={})
    _, target, timeout, service = fake.await_args.args
    assert (target, timeout, service) == (f"{AI}/ai/takeaways", AI_FEATURE_TIMEOUT_SECONDS, "AI")
