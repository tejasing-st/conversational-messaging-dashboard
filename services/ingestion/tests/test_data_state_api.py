"""Data state and single-call reads (spec 4 task T004; contracts/ingestion.md)."""

import pytest
from fastapi.testclient import TestClient

from ingestion.main import create_app
from ingestion.models import CallVersion, Channel

AGENT_HEADER = "agent_id,name,type\n"
CONV_HEADER = "call_id,steps,objection_raised,transcript\n"


def _call(call_id: str, updated_at: str) -> CallVersion:
    """Build an answered call version with fixed values apart from ID and update time."""
    return CallVersion(
        call_id=call_id, started_at="2026-10-12T22:01:06Z", ended_at="2026-10-12T22:06:20Z",
        duration_seconds=314, caller_number_hash="h_a", tracking_number="+1-555-0111",
        campaign_id=None, marketing_channel=Channel.organic, location_id="loc_01",
        answered=True, outcome="booked", revenue_usd=120.0, agent_id="agt_01",
        updated_at=updated_at,
    )


@pytest.fixture
def client(tmp_path) -> TestClient:
    """A client whose store holds two versions of "c 1/a" and one version of "c_2"."""
    app = create_app(db_path=tmp_path / "t.db")
    store = app.state.store
    with store.transaction() as conn:
        store.insert_call_versions(conn, [
            _call("c 1/a", "2026-10-13T10:00:00Z"), _call("c 1/a", "2026-10-12T10:00:00Z"),
            _call("c_2", "2026-10-12T10:00:00Z"),
        ])
    return TestClient(app)


def _upload(client: TestClient, file_type: str, body: str, mode: str = "merge"):
    """Upload CSV text and return the response."""
    return client.post(f"/uploads/{file_type}", params={"mode": mode},
                       files={"file": (f"{file_type}.csv", body.encode(), "text/csv")})


def test_data_state_is_null_before_any_upload(client) -> None:
    """With no upload yet both fields are null."""
    assert client.get("/data-state").json() == {"upload_id": None, "uploaded_at": None}


def test_data_state_changes_after_every_upload(client) -> None:
    """Each finished upload, merge or replace, even with no new rows, gives a new state."""
    _upload(client, "agents", AGENT_HEADER + "agt_01,Dana,human\n")
    first = client.get("/data-state").json()
    assert first["upload_id"] is not None and first["uploaded_at"]
    _upload(client, "agents", AGENT_HEADER + "agt_01,Dana,human\n")  # same rows again
    second = client.get("/data-state").json()
    assert second["upload_id"] > first["upload_id"]
    _upload(client, "agents", AGENT_HEADER + "agt_02,Lee,human\n", mode="replace")
    assert client.get("/data-state").json()["upload_id"] > second["upload_id"]


def test_call_versions_filtered_by_call_id(client) -> None:
    """?call_id= returns only that call's versions, oldest first; unknown gives []."""
    rows = client.get("/call-versions", params={"call_id": "c 1/a"}).json()
    assert [r["updated_at"] for r in rows] == ["2026-10-12T10:00:00Z", "2026-10-13T10:00:00Z"]
    assert {r["call_id"] for r in rows} == {"c 1/a"}
    assert client.get("/call-versions", params={"call_id": "nope"}).json() == []
    assert len(client.get("/call-versions").json()) == 3


def test_one_conversation_by_call_id(client) -> None:
    """GET /conversations/{call_id} returns one conversation; IDs with space or slash work."""
    _upload(client, "conversations", CONV_HEADER + '"c 1/a",greeting|qualify,true,Hi\n')
    resp = client.get("/conversations/c%201%2Fa")
    assert resp.status_code == 200
    assert resp.json() == {"call_id": "c 1/a", "steps": ["greeting", "qualify"],
                           "objection_raised": True, "transcript": "Hi"}


def test_missing_conversation_is_404(client) -> None:
    """A call with no conversation gives 404 with a plain message."""
    resp = client.get("/conversations/c_2")
    assert resp.status_code == 404
    assert resp.json()["message"] == "No conversation data for this call."
