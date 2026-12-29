"""Contract tests for GET /metrics/spend (T007; contracts/analytics-spend.openapi.yaml)."""

import httpx
import respx
from fastapi.testclient import TestClient

from analytics.main import create_app
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, spend_calls

INGESTION = "http://ingestion.test"
VIEW_KEYS = {
    "version_mode", "has_data", "empty_message", "period", "totals", "campaigns", "channels",
    "locations", "chart", "location_caption",
}
LOCATION_CAPTION = ("Location spend is estimated by splitting each campaign's budget by its "
                    "share of calls at each location.")


def _client() -> TestClient:
    """Build an Analytics client pointing at a fake Ingestion."""
    return TestClient(create_app(ingestion_url=INGESTION))


def _mock_ingestion(calls: list[dict], campaigns: list[dict], locations: list[dict]) -> None:
    """Make the fake Ingestion return the given data.

    Args:
        calls: Call versions to return.
        campaigns: Campaigns to return.
        locations: Locations to return.
    """
    respx.get(f"{INGESTION}/call-versions").mock(return_value=httpx.Response(200, json=calls))
    respx.get(f"{INGESTION}/campaigns").mock(return_value=httpx.Response(200, json=campaigns))
    respx.get(f"{INGESTION}/locations").mock(return_value=httpx.Response(200, json=locations))


@respx.mock
def test_spend_shape() -> None:
    """A 200 response carries every SpendView field and the period."""
    _mock_ingestion(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    response = _client().get("/metrics/spend", params={"version_mode": "latest"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == VIEW_KEYS
    assert body["version_mode"] == "latest"
    assert body["has_data"] is True
    assert body["empty_message"] is None
    assert body["period"] == {"start": "2026-10-10", "end": "2026-10-12", "days": 3}
    assert body["location_caption"] == LOCATION_CAPTION


@respx.mock
def test_no_calls_gives_empty_state() -> None:
    """With no calls loaded the view is empty with a plain message."""
    _mock_ingestion([], SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    body = _client().get("/metrics/spend", params={"version_mode": "latest"}).json()
    assert body["has_data"] is False
    assert body["empty_message"] == "No calls loaded yet. Upload a calls file to see spend."
    assert body["period"] is None
    assert body["totals"] is None
    assert body["campaigns"] == body["channels"] == body["locations"] == body["chart"] == []
    assert body["location_caption"] == LOCATION_CAPTION


def test_bad_version_mode_is_422_problem() -> None:
    """An unknown version_mode is rejected with the shared error shape."""
    response = _client().get("/metrics/spend", params={"version_mode": "newest"})
    assert response.status_code == 422
    assert "message" in response.json()


def test_missing_version_mode_is_422_problem() -> None:
    """version_mode is required."""
    response = _client().get("/metrics/spend")
    assert response.status_code == 422
    assert "message" in response.json()


@respx.mock
def test_ingestion_down_is_502_problem() -> None:
    """If Ingestion cannot be reached, the answer is 502 with a plain message."""
    respx.get(f"{INGESTION}/call-versions").mock(side_effect=httpx.ConnectError("down"))
    respx.get(f"{INGESTION}/campaigns").mock(side_effect=httpx.ConnectError("down"))
    respx.get(f"{INGESTION}/locations").mock(side_effect=httpx.ConnectError("down"))
    response = _client().get("/metrics/spend", params={"version_mode": "latest"})
    assert response.status_code == 502
    body = response.json()
    assert body["message"] == ("The dashboard can't reach the data right now. "
                               "Please try again in a minute.")
    assert body["details"] == {"service": "Ingestion"}
