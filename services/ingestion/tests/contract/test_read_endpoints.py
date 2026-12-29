"""Contract tests for GET /call-versions, /campaigns, /locations (task T014).

Shapes follow contracts/ingestion.openapi.yaml.
"""

import pytest
from fastapi.testclient import TestClient

from ingestion.main import create_app
from ingestion.models import CallVersion, Campaign, Channel, Location


@pytest.fixture
def client_and_store(tmp_path):
    """Provide a test client and its store, pre-loaded with one row of each kind."""
    app = create_app(db_path=tmp_path / "t.db")
    store = app.state.store
    with store.transaction() as conn:
        store.insert_call_versions(conn, [CallVersion(
            call_id="c_1", started_at="2026-10-12T22:01:06Z", ended_at="2026-10-12T22:06:20Z",
            duration_seconds=314, caller_number_hash="h_a", tracking_number="+1-555-0111",
            campaign_id=None, marketing_channel=Channel.organic, location_id="loc_01",
            answered=True, outcome=None, revenue_usd=None, agent_id="agt_1",
            updated_at="2026-10-12T22:06:37Z",
        )])
        store.upsert_campaigns(conn, [Campaign(campaign_id="cmp_01", name="Search",
                                               channel=Channel.paid_search, daily_budget_usd=150)])
        store.upsert_locations(conn, [Location(location_id="loc_01", name="Northside",
                                               timezone="America/New_York")])
    return TestClient(app), store


def test_call_versions_endpoint(client_and_store) -> None:
    """GET /call-versions returns every CallVersion with nulls and 'Z' timestamps."""
    client, _ = client_and_store
    body = client.get("/call-versions").json()
    assert body == [{
        "call_id": "c_1", "started_at": "2026-10-12T22:01:06Z",
        "ended_at": "2026-10-12T22:06:20Z", "duration_seconds": 314,
        "caller_number_hash": "h_a", "tracking_number": "+1-555-0111", "campaign_id": None,
        "marketing_channel": "organic", "location_id": "loc_01", "answered": True,
        "outcome": None, "revenue_usd": None, "agent_id": "agt_1",
        "updated_at": "2026-10-12T22:06:37Z",
    }]


def test_campaigns_endpoint(client_and_store) -> None:
    """GET /campaigns returns every Campaign."""
    client, _ = client_and_store
    assert client.get("/campaigns").json() == [
        {"campaign_id": "cmp_01", "name": "Search", "channel": "paid_search",
         "daily_budget_usd": 150.0}
    ]


def test_locations_endpoint(client_and_store) -> None:
    """GET /locations returns every Location."""
    client, _ = client_and_store
    assert client.get("/locations").json() == [
        {"location_id": "loc_01", "name": "Northside", "timezone": "America/New_York"}
    ]
