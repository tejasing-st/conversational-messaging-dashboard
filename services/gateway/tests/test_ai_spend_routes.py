"""Gateway routes for the AI spend page (spec 4 task T034; contracts/gateway.md)."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx
from fastapi import Response
from fastapi.testclient import TestClient

from gateway.main import create_app
from gateway.routes import READ_TIMEOUT_SECONDS

AI = "http://ai.test"
ROUTES = [("/api/ai/spend", f"{AI}/ai/spend"),
          ("/api/ai/spend/report.md", f"{AI}/ai/spend/report.md")]


def _client() -> TestClient:
    """Build a gateway client pointing at fake backends."""
    return TestClient(create_app(ingestion_url="http://i.test", analytics_url="http://a.test",
                                 ai_url=AI))


@respx.mock
def test_spend_json_passes_through() -> None:
    """GET /api/ai/spend returns the AI service's body unchanged."""
    respx.get(f"{AI}/ai/spend").mock(return_value=httpx.Response(200, json={"total_usd": 1.2}))
    assert _client().get("/api/ai/spend").json() == {"total_usd": 1.2}


@respx.mock
def test_report_keeps_type_and_download_header() -> None:
    """The markdown keeps its Content-Type and Content-Disposition."""
    respx.get(f"{AI}/ai/spend/report.md").mock(return_value=httpx.Response(
        200, text="# AI spend", headers={
            "content-type": "text/markdown; charset=utf-8",
            "content-disposition": 'attachment; filename="ai-spend.md"'}))
    response = _client().get("/api/ai/spend/report.md")
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.headers["content-disposition"] == 'attachment; filename="ai-spend.md"'
    assert response.text == "# AI spend"


@respx.mock
@pytest.mark.parametrize(("path", "target"), ROUTES)
def test_ai_down_is_502(path, target) -> None:
    """AI service unreachable: 502 naming AI."""
    respx.get(target).mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get(path)
    assert (response.status_code, response.json()["details"]) == (502, {"service": "AI"})


@pytest.mark.parametrize(("path", "target"), ROUTES)
def test_timeouts(path, target) -> None:
    """Both routes use the 10-second read timeout."""
    fake = AsyncMock(return_value=Response(content=b"{}", media_type="application/json"))
    with patch("gateway.routes.forward", fake):
        _client().get(path)
    _, got_target, got_timeout, got_service = fake.await_args.args
    assert (got_target, got_timeout, got_service) == (target, READ_TIMEOUT_SECONDS, "AI")
