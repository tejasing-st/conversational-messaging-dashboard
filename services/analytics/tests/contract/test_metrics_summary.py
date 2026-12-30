"""Contract tests for GET /metrics/summary?version_mode=latest (T045).

Shapes follow contracts/analytics.openapi.yaml (MetricsSummary, Problem).
"""

import httpx
import respx
from fastapi.testclient import TestClient

from analytics.main import create_app
from conftest import CAMPAIGNS, make_call

INGESTION = "http://ingestion.test"
SUMMARY_KEYS = {
    "version_mode", "has_data", "total_calls", "answer_rate", "booking_rate", "outcome_breakdown",
    "total_revenue", "revenue_per_call", "average_booking_value", "calls_by_day",
    "average_duration_seconds", "calls_by_campaign",
}
# Spec 3 adds the optional confidence badge to this shape (FR-225; data-model.md).
NOTE_KEYS = {"value", "numerator", "denominator", "denominator_label", "note", "confidence"}


def _client() -> TestClient:
    """Build an Analytics client pointing at a fake Ingestion."""
    return TestClient(create_app(ingestion_url=INGESTION))


def _mock_ingestion(calls: list[dict], campaigns: list[dict]) -> None:
    """Make the fake Ingestion return the given data.

    Args:
        calls: Call versions to return.
        campaigns: Campaigns to return.
    """
    respx.get(f"{INGESTION}/call-versions").mock(return_value=httpx.Response(200, json=calls))
    respx.get(f"{INGESTION}/campaigns").mock(return_value=httpx.Response(200, json=campaigns))
    respx.get(f"{INGESTION}/locations").mock(return_value=httpx.Response(200, json=[]))


@respx.mock
def test_summary_shape() -> None:
    """A 200 response carries every MetricsSummary field in contract form."""
    _mock_ingestion([make_call("c_1"), make_call("c_2", outcome="missed", revenue_usd=None,
                                                 answered=False)], CAMPAIGNS)
    response = _client().get("/metrics/summary", params={"version_mode": "latest"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == SUMMARY_KEYS
    assert body["version_mode"] == "latest"
    assert body["has_data"] is True
    assert body["total_calls"] == 2
    for key in ("answer_rate", "booking_rate", "revenue_per_call", "average_booking_value",
                "average_duration_seconds"):
        assert set(body[key]) == NOTE_KEYS
    assert body["answer_rate"]["value"] == 0.5
    assert body["booking_rate"]["value"] == 1.0
    assert body["booking_rate"]["denominator_label"] == "answered calls"
    assert set(body["outcome_breakdown"][0]) == {"label", "count", "share", "denominator",
                                                    "confidence"}
    assert body["calls_by_day"] == [{"date": "2026-10-12", "count": 2}]


@respx.mock
def test_empty_data_has_data_false() -> None:
    """With nothing loaded, has_data is false so the UI can ask for an upload."""
    _mock_ingestion([], [])
    body = _client().get("/metrics/summary", params={"version_mode": "latest"}).json()
    assert body["has_data"] is False
    assert body["total_calls"] == 0
    assert body["answer_rate"]["value"] is None
    assert body["answer_rate"]["note"] == "No calls yet"


@respx.mock
def test_ingestion_down_returns_502_problem() -> None:
    """If Ingestion cannot be reached, Analytics answers 502 with the plain message."""
    respx.get(f"{INGESTION}/call-versions").mock(side_effect=httpx.ConnectError("refused"))
    respx.get(f"{INGESTION}/campaigns").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/metrics/summary", params={"version_mode": "latest"})
    assert response.status_code == 502
    assert response.json()["message"] == (
        "The dashboard can't reach the data right now. Please try again in a minute."
    )
