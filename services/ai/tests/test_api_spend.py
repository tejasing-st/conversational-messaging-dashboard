"""Contract tests for GET /ai/spend and GET /ai/spend/report.md (spec 4 task T033)."""

from fastapi.testclient import TestClient

from ai.config import Settings
from ai.main import create_app

REPORT_KEYS = {"as_of", "logged_usd", "outside_usd", "total_usd", "cap_usd", "left_usd",
               "by_purpose", "by_model", "recent", "quality"}


def _client(tmp_path, key=None) -> TestClient:
    """AI service app; no key by default."""
    settings = Settings(api_key=key, db_path=tmp_path / "ai.db", spend_offset_usd=2.5)
    return TestClient(create_app(settings=settings, model_client=None))


def test_spend_works_with_no_key(tmp_path) -> None:
    """The JSON report needs no key."""
    response = _client(tmp_path).get("/ai/spend")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == REPORT_KEYS
    assert (body["outside_usd"], body["total_usd"], body["left_usd"]) == (2.5, 2.5, 247.5)
    assert len(body["by_purpose"]) == 5


def test_markdown_download(tmp_path) -> None:
    """The markdown route is text/markdown with the download header, and needs no key."""
    response = _client(tmp_path).get("/ai/spend/report.md")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.headers["content-disposition"] == 'attachment; filename="ai-spend.md"'
    assert response.text.startswith("# AI spend")
    assert "$247.50" in response.text
