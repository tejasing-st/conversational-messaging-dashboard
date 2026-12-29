"""Contract test for POST /ai/takeaways (spec 4 task T045; contracts/ai.md)."""

import httpx
import respx
from fakes import QueueModelClient, failure, parsed_result
from fastapi.testclient import TestClient
from takeaway_views import summary_view
from test_takeaways import good_dashboard

from ai.config import Settings
from ai.main import create_app

A = "http://analytics.test"
I = "http://ingestion.test"
RESULT_KEYS = {"status", "takeaways", "dropped", "message", "cached", "cost_usd"}


def _client(tmp_path, model, key="sk-ant-test") -> TestClient:
    """AI service app with fake backends."""
    settings = Settings(api_key=key, analytics_url=A, ingestion_url=I,
                        db_path=tmp_path / "ai.db")
    return TestClient(create_app(settings=settings, model_client=model))


def _backends() -> None:
    """Mock data state and the Dashboard view."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": 1, "uploaded_at": "2026-12-01T00:00:00Z"}))
    respx.get(f"{A}/metrics/summary").mock(return_value=httpx.Response(200, json=summary_view()))


@respx.mock
def test_ok_shape(tmp_path) -> None:
    """200 with the TakeawaysResult shape; each takeaway has figures."""
    _backends()
    body = _client(tmp_path, QueueModelClient([parsed_result(good_dashboard())])).post(
        "/ai/takeaways", json={"page": "dashboard", "version_mode": "latest"}).json()
    assert set(body) == RESULT_KEYS and body["status"] == "ok"
    assert set(body["takeaways"][0]) == {"statement", "next_step", "figures"}
    assert body["takeaways"][0]["figures"] == [{"label": "Answer rate", "shown_value": "81.2%"}]


@respx.mock
def test_unchecked_is_200(tmp_path) -> None:
    """A refused answer is 200 unchecked."""
    _backends()
    response = _client(tmp_path, QueueModelClient([failure("refusal")])).post(
        "/ai/takeaways", json={"page": "dashboard", "version_mode": "latest"})
    assert response.status_code == 200 and response.json()["status"] == "unchecked"


def test_bad_page_is_422(tmp_path) -> None:
    """Only dashboard and spend are accepted."""
    response = _client(tmp_path, QueueModelClient([])).post(
        "/ai/takeaways", json={"page": "agents", "version_mode": "latest"})
    assert response.status_code == 422


@respx.mock
def test_no_key_409_and_analytics_down_502(tmp_path) -> None:
    """No key is 409; Analytics down is 502 naming it."""
    _backends()
    off = _client(tmp_path, None, key=None).post(
        "/ai/takeaways", json={"page": "dashboard", "version_mode": "latest"})
    assert off.status_code == 409
    assert off.json()["message"] == "AI takeaways are off. Add a Claude key to turn them on."
    respx.get(f"{A}/metrics/summary").mock(side_effect=httpx.ConnectError("down"))
    down = _client(tmp_path, QueueModelClient([])).post(
        "/ai/takeaways", json={"page": "dashboard", "version_mode": "latest"})
    assert (down.status_code, down.json()["details"]) == (502, {"service": "Analytics"})
