"""Store and API tests for conversations and agents uploads (spec 3 task T009).

Shapes follow specs/003-agent-analysis-scoring/contracts/ingestion.md.
"""

import pytest
from fastapi.testclient import TestClient

from ingestion.main import create_app
from ingestion.models import CallVersion, Channel

CONV_HEADER = "call_id,steps,objection_raised,transcript\n"
AGENT_HEADER = "agent_id,name,type\n"


def _call(call_id: str, answered: bool, updated_at: str = "2026-10-12T22:06:37Z") -> CallVersion:
    """Build a call version with fixed values apart from ID, answered flag and update time."""
    return CallVersion(
        call_id=call_id, started_at="2026-10-12T22:01:06Z", ended_at="2026-10-12T22:06:20Z",
        duration_seconds=314, caller_number_hash="h_a", tracking_number="+1-555-0111",
        campaign_id=None, marketing_channel=Channel.organic, location_id="loc_01",
        answered=answered, outcome=None, revenue_usd=None,
        agent_id="agt_01" if answered else None, updated_at=updated_at,
    )


@pytest.fixture
def client(tmp_path) -> TestClient:
    """Provide a test client whose store holds one answered and one unanswered call."""
    app = create_app(db_path=tmp_path / "t.db")
    store = app.state.store
    with store.transaction() as conn:
        store.insert_call_versions(conn, [_call("c_1", True), _call("c_2", False)])
    return TestClient(app)


def _upload(client: TestClient, file_type: str, body: str, mode: str = "merge"):
    """Upload CSV text and return the response."""
    return client.post(
        f"/uploads/{file_type}", params={"mode": mode},
        files={"file": (f"{file_type}.csv", body.encode(), "text/csv")},
    )


def test_get_conversations_returns_stored_rows(client) -> None:
    """GET /conversations returns each stored conversation with steps as a list."""
    resp = _upload(client, "conversations",
                   CONV_HEADER + "c_1,greeting|identify_need|offer_booking,true,Hi there\n")
    assert resp.status_code == 200
    assert resp.json()["rows_loaded"] == 1
    assert client.get("/conversations").json() == [{
        "call_id": "c_1", "steps": ["greeting", "identify_need", "offer_booking"],
        "objection_raised": True, "transcript": "Hi there",
    }]


def test_get_agents_returns_stored_rows(client) -> None:
    """GET /agents returns each stored agent; an empty name is null."""
    resp = _upload(client, "agents", AGENT_HEADER + "agt_01,Dana,human\nagt_25,,ai\n")
    assert resp.status_code == 200
    assert client.get("/agents").json() == [
        {"agent_id": "agt_01", "name": "Dana", "type": "human"},
        {"agent_id": "agt_25", "name": None, "type": "ai"},
    ]


def test_merge_replaces_same_key(client) -> None:
    """Merge keeps other rows and overwrites a row with the same key."""
    _upload(client, "agents", AGENT_HEADER + "agt_01,Dana,human\nagt_02,Lee,human\n")
    _upload(client, "agents", AGENT_HEADER + "agt_01,Dana B,ai\n")
    assert client.get("/agents").json() == [
        {"agent_id": "agt_01", "name": "Dana B", "type": "ai"},
        {"agent_id": "agt_02", "name": "Lee", "type": "human"},
    ]
    _upload(client, "conversations", CONV_HEADER + "c_1,greeting,false,\n")
    _upload(client, "conversations", CONV_HEADER + "c_1,qualify,true,x\n")
    assert client.get("/conversations").json() == [
        {"call_id": "c_1", "steps": ["qualify"], "objection_raised": True, "transcript": "x"},
    ]


def test_replace_clears_only_that_table(client) -> None:
    """Replace deletes stored rows of that file type only."""
    _upload(client, "agents", AGENT_HEADER + "agt_01,Dana,human\nagt_02,Lee,human\n")
    _upload(client, "conversations", CONV_HEADER + "c_1,greeting,false,\n")
    _upload(client, "agents", AGENT_HEADER + "agt_03,Kim,ai\n", mode="replace")
    assert client.get("/agents").json() == [{"agent_id": "agt_03", "name": "Kim", "type": "ai"}]
    assert len(client.get("/conversations").json()) == 1
    assert len(client.get("/call-versions").json()) == 2

    _upload(client, "conversations", CONV_HEADER + "c_1,qualify,false,\n", mode="replace")
    assert len(client.get("/agents").json()) == 1


def test_warning_for_unknown_call_id(client) -> None:
    """A conversation whose call_id is not in calls loads with a warning."""
    body = _upload(client, "conversations", CONV_HEADER + "c_9,greeting,false,\n").json()
    assert body["rows_loaded"] == 1
    assert body["warnings"] == 1
    assert "c_9" in body["issues"][0]["reason"]
    assert body["issues"][0]["severity"] == "warning"
    assert body["issues"][0]["row_number"] == 2


def test_warning_for_unanswered_call(client) -> None:
    """A conversation for a call whose latest version was not answered loads with a warning."""
    body = _upload(client, "conversations", CONV_HEADER + "c_2,greeting,false,\n").json()
    assert body["rows_loaded"] == 1
    assert body["warnings"] == 1
    assert "not answered" in body["issues"][0]["reason"]


def test_no_warning_for_answered_call(client) -> None:
    """A conversation for an answered call loads without a warning."""
    body = _upload(client, "conversations", CONV_HEADER + "c_1,greeting,false,\n").json()
    assert body["warnings"] == 0
    assert body["issues"] == []


def test_missing_column_rejected(client) -> None:
    """An agents file without the type column is rejected whole with missing_columns."""
    resp = _upload(client, "agents", "agent_id,name\nagt_01,Dana\n")
    assert resp.status_code == 422
    assert "type" in resp.json()["details"]["missing_columns"]
    assert client.get("/agents").json() == []
