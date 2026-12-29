"""Contract test for POST /ai/call-summaries (spec 4 task T054; contracts/ai.md)."""

import httpx
import respx
from fakes import QueueModelClient, failure, parsed_result
from fastapi.testclient import TestClient
from test_summaries import CONVERSATION, GOOD, HASH, I, version

from ai.config import Settings
from ai.main import create_app

KEYS = {"call_id", "updated_at", "summary", "went_well", "could_be_better", "cached", "cost_usd"}


def _client(tmp_path, model, key="sk-ant-test") -> TestClient:
    """AI service app with fake backends."""
    settings = Settings(api_key=key, ingestion_url=I, analytics_url="http://a.test",
                        db_path=tmp_path / "ai.db")
    return TestClient(create_app(settings=settings, model_client=model))


def _backends(conversation=True, versions=True) -> None:
    """Mock versions, conversation and agents."""
    respx.get(f"{I}/call-versions").mock(return_value=httpx.Response(
        200, json=[version("2026-10-13T09:00:00Z")] if versions else []))
    respx.get(f"{I}/conversations/c_1").mock(return_value=httpx.Response(
        200, json=CONVERSATION) if conversation else httpx.Response(
        404, json={"message": "No conversation data for this call.", "details": None}))
    respx.get(f"{I}/agents").mock(return_value=httpx.Response(200, json=[]))


def _post(client):
    """POST the summary request."""
    return client.post("/ai/call-summaries", json={"call_id": "c_1"})


@respx.mock
def test_shape_and_cache(tmp_path) -> None:
    """200 with the CallSummary shape; a repeat is cached; no hash in the body."""
    _backends()
    client = _client(tmp_path, QueueModelClient([parsed_result(GOOD)]))
    first = _post(client)
    assert first.status_code == 200 and set(first.json()) == KEYS
    assert _post(client).json()["cached"] is True
    assert HASH not in first.text


@respx.mock
def test_404s(tmp_path) -> None:
    """No conversation and unknown call are 404 Problems."""
    _backends(conversation=False)
    response = _post(_client(tmp_path, QueueModelClient([])))
    assert (response.status_code, response.json()["message"]) == (
        404, "No conversation data for this call.")
    _backends(versions=False)
    response = _post(_client(tmp_path, QueueModelClient([])))
    assert (response.status_code, response.json()["message"]) == (404, "No call with this ID.")


@respx.mock
def test_unusable_is_502_and_no_key_is_409(tmp_path) -> None:
    """A refused answer is 502; no key is 409."""
    _backends()
    bad = _post(_client(tmp_path, QueueModelClient([failure("refusal")])))
    assert (bad.status_code, bad.json()["message"]) == (
        502, "The AI couldn't summarise this call. Try again.")
    (tmp_path / "nokey").mkdir()
    off = _post(_client(tmp_path / "nokey", None, key=None))
    assert off.status_code == 409


@respx.mock
def test_ingestion_down_is_502(tmp_path) -> None:
    """Ingestion unreachable: 502 naming Ingestion."""
    respx.get(f"{I}/call-versions").mock(side_effect=httpx.ConnectError("down"))
    response = _post(_client(tmp_path, QueueModelClient([])))
    assert (response.status_code, response.json()["details"]) == (502, {"service": "Ingestion"})
