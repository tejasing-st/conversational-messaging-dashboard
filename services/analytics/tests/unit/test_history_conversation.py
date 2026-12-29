"""CallHistory.has_conversation (spec 4 task T052)."""

import asyncio

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from analytics.history import build_history
from analytics.ingestion_client import IngestionClient, IngestionUnavailable
from analytics.main import create_app
from conftest import CAMPAIGNS, make_call

INGESTION = "http://ingestion.test"


def test_build_history_carries_the_flag() -> None:
    """build_history sets has_conversation from its argument (default False)."""
    calls = [make_call("c_1")]
    assert build_history("c_1", calls, CAMPAIGNS, [], has_conversation=True).has_conversation
    assert build_history("c_1", calls, CAMPAIGNS, []).has_conversation is False


@respx.mock
def test_get_conversation_found_missing_and_down() -> None:
    """200 gives the conversation, 404 gives None, a 5xx is IngestionUnavailable."""
    client = IngestionClient(INGESTION)
    respx.get(f"{INGESTION}/conversations/c%2F1").mock(
        return_value=httpx.Response(200, json={"call_id": "c/1", "steps": []}))
    respx.get(f"{INGESTION}/conversations/c_2").mock(return_value=httpx.Response(
        404, json={"message": "No conversation data for this call.", "details": None}))
    respx.get(f"{INGESTION}/conversations/c_3").mock(return_value=httpx.Response(503))
    assert asyncio.run(client.get_conversation("c/1"))["call_id"] == "c/1"
    assert asyncio.run(client.get_conversation("c_2")) is None
    with pytest.raises(IngestionUnavailable):
        asyncio.run(client.get_conversation("c_3"))


@pytest.mark.parametrize(("status", "expected"), [(200, True), (404, False)])
@respx.mock
def test_history_endpoint_sets_flag(status, expected) -> None:
    """GET /calls/{id}/history is true when a conversation exists, false otherwise."""
    respx.get(f"{INGESTION}/call-versions").mock(
        return_value=httpx.Response(200, json=[make_call("c_9")]))
    respx.get(f"{INGESTION}/campaigns").mock(return_value=httpx.Response(200, json=CAMPAIGNS))
    respx.get(f"{INGESTION}/locations").mock(return_value=httpx.Response(200, json=[]))
    respx.get(f"{INGESTION}/agents").mock(return_value=httpx.Response(200, json=[]))
    respx.get(f"{INGESTION}/conversations/c_9").mock(
        return_value=httpx.Response(status, json={"call_id": "c_9"}))
    body = TestClient(create_app(ingestion_url=INGESTION)).get("/calls/c_9/history").json()
    assert body["has_conversation"] is expected
