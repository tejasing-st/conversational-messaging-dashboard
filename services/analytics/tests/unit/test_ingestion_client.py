"""Tests for the Analytics -> Ingestion REST client (task T016)."""

import asyncio

import httpx
import pytest
import respx

from analytics.ingestion_client import (
    READ_TIMEOUT_SECONDS,
    IngestionClient,
    IngestionUnavailable,
)

BASE = "http://ingestion.test"


def _run(coro):
    """Run a coroutine to completion in a fresh event loop."""
    return asyncio.run(coro)


@respx.mock
def test_fetches_all_three_collections() -> None:
    """The client returns the JSON lists from /call-versions, /campaigns and /locations."""
    respx.get(f"{BASE}/call-versions").mock(return_value=httpx.Response(200, json=[{"call_id": "c_1"}]))
    respx.get(f"{BASE}/campaigns").mock(return_value=httpx.Response(200, json=[{"campaign_id": "cmp_01"}]))
    respx.get(f"{BASE}/locations").mock(return_value=httpx.Response(200, json=[{"location_id": "loc_01"}]))
    client = IngestionClient(BASE)
    assert _run(client.fetch_call_versions()) == [{"call_id": "c_1"}]
    assert _run(client.fetch_campaigns()) == [{"campaign_id": "cmp_01"}]
    assert _run(client.fetch_locations()) == [{"location_id": "loc_01"}]


@respx.mock
def test_unreachable_ingestion_raises_plain_error() -> None:
    """A connection failure becomes IngestionUnavailable with a plain-language message."""
    respx.get(f"{BASE}/call-versions").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(IngestionUnavailable) as err:
        _run(IngestionClient(BASE).fetch_call_versions())
    assert "can't reach" in str(err.value)


@respx.mock
def test_timeout_raises_plain_error() -> None:
    """A read timeout becomes IngestionUnavailable."""
    respx.get(f"{BASE}/campaigns").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(IngestionUnavailable):
        _run(IngestionClient(BASE).fetch_campaigns())


@respx.mock
def test_server_error_raises_plain_error() -> None:
    """A 5xx answer from Ingestion becomes IngestionUnavailable."""
    respx.get(f"{BASE}/locations").mock(return_value=httpx.Response(500, json={}))
    with pytest.raises(IngestionUnavailable):
        _run(IngestionClient(BASE).fetch_locations())


def test_read_timeout_is_ten_seconds() -> None:
    """Reads use the 10-second timeout from research.md."""
    assert READ_TIMEOUT_SECONDS == 10.0
