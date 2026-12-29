"""Tests for the conversations and agents reads on the Ingestion client (spec 3 task T015)."""

import asyncio

import httpx
import pytest
import respx

from analytics.ingestion_client import IngestionClient, IngestionUnavailable

BASE = "http://ingestion.test"


@respx.mock
def test_fetches_conversations_and_agents() -> None:
    """The client returns the JSON lists from /conversations and /agents."""
    conv = [{"call_id": "c_1", "steps": ["greeting"], "objection_raised": False, "transcript": ""}]
    agents = [{"agent_id": "agt_01", "name": "Dana", "type": "human"}]
    respx.get(f"{BASE}/conversations").mock(return_value=httpx.Response(200, json=conv))
    respx.get(f"{BASE}/agents").mock(return_value=httpx.Response(200, json=agents))
    client = IngestionClient(BASE)
    assert asyncio.run(client.fetch_conversations()) == conv
    assert asyncio.run(client.fetch_agents()) == agents


@respx.mock
@pytest.mark.parametrize("path", ["/conversations", "/agents"])
def test_server_error_raises_unavailable(path: str) -> None:
    """A 5xx answer or timeout becomes IngestionUnavailable, as for the other reads."""
    respx.get(f"{BASE}{path}").mock(return_value=httpx.Response(503))
    client = IngestionClient(BASE)
    method = client.fetch_conversations if path == "/conversations" else client.fetch_agents
    with pytest.raises(IngestionUnavailable):
        asyncio.run(method())
    respx.get(f"{BASE}{path}").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(IngestionUnavailable):
        asyncio.run(method())
