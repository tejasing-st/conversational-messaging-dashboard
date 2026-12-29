"""Gateway routes for questions (spec 4 task T022; contracts/gateway.md)."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx
from fastapi import Response
from fastapi.testclient import TestClient

from gateway.main import create_app
from gateway.routes import AI_FEATURE_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS

INGESTION = "http://ingestion.test"
ANALYTICS = "http://analytics.test"
AI = "http://ai.test"
ROUTES = [
    ("get", "/api/query/options", f"{ANALYTICS}/query/options", READ_TIMEOUT_SECONDS,
     "Analytics"),
    ("post", "/api/query", f"{ANALYTICS}/query", READ_TIMEOUT_SECONDS, "Analytics"),
    ("post", "/api/ai/questions", f"{AI}/ai/questions", AI_FEATURE_TIMEOUT_SECONDS, "AI"),
]


def _client() -> TestClient:
    """Build a gateway client pointing at fake backends."""
    return TestClient(create_app(ingestion_url=INGESTION, analytics_url=ANALYTICS, ai_url=AI))


@respx.mock
@pytest.mark.parametrize(("method", "path", "target", "timeout", "service"), ROUTES)
def test_status_and_body_pass_through(method, path, target, timeout, service) -> None:
    """Each route forwards the body and returns the backend's status and body unchanged."""
    problem = {"message": "Questions can be up to 500 characters.", "details": None}
    route = getattr(respx, method)(target).mock(return_value=httpx.Response(422, json=problem))
    kwargs = {"json": {"question": "Which channel?"}} if method == "post" else {}
    response = getattr(_client(), method)(path, **kwargs)
    assert (response.status_code, response.json()) == (422, problem)
    if method == "post":
        assert route.calls.last.request.content == b'{"question":"Which channel?"}'


@respx.mock
@pytest.mark.parametrize(("method", "path", "target", "timeout", "service"), ROUTES)
def test_backend_down_is_502_naming_service(method, path, target, timeout, service) -> None:
    """When the owning service is down the gateway answers 502 naming it."""
    getattr(respx, method)(target).mock(side_effect=httpx.ConnectError("refused"))
    response = getattr(_client(), method)(path)
    assert response.status_code == 502
    assert response.json()["details"] == {"service": service}


@pytest.mark.parametrize(("method", "path", "target", "timeout", "service"), ROUTES)
def test_timeouts(method, path, target, timeout, service) -> None:
    """Options and query use 10 s; AI questions use 60 s."""
    fake = AsyncMock(return_value=Response(content=b"{}", media_type="application/json"))
    with patch("gateway.routes.forward", fake):
        getattr(_client(), method)(path)
    _, got_target, got_timeout, got_service = fake.await_args.args
    assert (got_target, got_timeout, got_service) == (target, timeout, service)
    assert AI_FEATURE_TIMEOUT_SECONDS == 60.0
