"""forward keeps the backend's Content-Disposition header (spec 4 task T013)."""

import asyncio

import httpx
import respx
from starlette.requests import Request

from gateway.routes import forward

AI = "http://ai.test"


def _request() -> Request:
    """A bare GET request as the UI would send it."""
    scope = {"type": "http", "method": "GET", "path": "/x", "headers": [], "query_string": b""}

    async def receive():
        """Empty request body."""
        return {"type": "http.request", "body": b""}

    return Request(scope, receive)


@respx.mock
def test_content_disposition_is_kept() -> None:
    """A download header from the backend reaches the UI."""
    respx.get(f"{AI}/ai/spend/report.md").mock(return_value=httpx.Response(
        200, text="# AI spend", headers={"content-type": "text/markdown; charset=utf-8",
                                         "content-disposition": 'attachment; filename="ai-spend.md"'}))
    response = asyncio.run(forward(_request(), f"{AI}/ai/spend/report.md", 10, "AI"))
    assert response.headers["content-disposition"] == 'attachment; filename="ai-spend.md"'
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.body == b"# AI spend"


@respx.mock
def test_no_disposition_when_backend_sends_none() -> None:
    """JSON answers carry no download header."""
    respx.get(f"{AI}/ai/spend").mock(return_value=httpx.Response(200, json={"a": 1}))
    response = asyncio.run(forward(_request(), f"{AI}/ai/spend", 10, "AI"))
    assert "content-disposition" not in response.headers
