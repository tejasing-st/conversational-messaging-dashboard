"""Tests for the gateway forwarding helper (task T018)."""

import httpx
import respx
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from gateway.errors import install_error_handlers
from gateway.routes import READ_TIMEOUT_SECONDS, UPLOAD_TIMEOUT_SECONDS, forward

BACKEND = "http://backend.test"


def _app() -> TestClient:
    """Build a tiny app whose /probe route forwards to the fake backend."""
    app = FastAPI()
    install_error_handlers(app)

    @app.api_route("/probe", methods=["GET", "POST"])
    async def probe(request: Request):
        """Forward the request to the backend's /target path."""
        return await forward(request, f"{BACKEND}/target", READ_TIMEOUT_SECONDS, "Analytics")

    return TestClient(app)


@respx.mock
def test_passes_query_body_and_response_through_unchanged() -> None:
    """Method, query string and body go to the backend; its status and body come back."""
    route = respx.post(f"{BACKEND}/target").mock(
        return_value=httpx.Response(201, json={"ok": True})
    )
    response = _app().post("/probe?mode=merge", content=b"abc",
                           headers={"content-type": "text/plain"})
    assert response.status_code == 201
    assert response.json() == {"ok": True}
    sent = route.calls.last.request
    assert sent.url.params["mode"] == "merge"
    assert sent.content == b"abc"
    assert sent.headers["content-type"] == "text/plain"


@respx.mock
def test_backend_problem_responses_pass_through() -> None:
    """A backend 422 Problem reaches the caller unchanged."""
    problem = {"message": "Missing columns: outcome.", "details": {"missing_columns": ["outcome"]}}
    respx.get(f"{BACKEND}/target").mock(return_value=httpx.Response(422, json=problem))
    response = _app().get("/probe")
    assert response.status_code == 422
    assert response.json() == problem


@respx.mock
def test_unreachable_backend_returns_502_problem() -> None:
    """A connection failure becomes 502 with a plain message."""
    respx.get(f"{BACKEND}/target").mock(side_effect=httpx.ConnectError("refused"))
    response = _app().get("/probe")
    assert response.status_code == 502
    body = response.json()
    assert body["message"] == (
        "The dashboard can't reach the data right now. Please try again in a minute."
    )
    assert body["details"] == {"service": "Analytics"}


@respx.mock
def test_timeout_returns_502_problem() -> None:
    """A timeout becomes 502 with the same plain message."""
    respx.get(f"{BACKEND}/target").mock(side_effect=httpx.ReadTimeout("slow"))
    assert _app().get("/probe").status_code == 502


def test_timeouts_match_research() -> None:
    """Reads wait 10 seconds and uploads 60 seconds (research.md)."""
    assert (READ_TIMEOUT_SECONDS, UPLOAD_TIMEOUT_SECONDS) == (10.0, 60.0)
