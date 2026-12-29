"""Contract tests for GET /calls/{call_id}/history (T063).

Shapes follow contracts/analytics.openapi.yaml (CallHistory, Problem).
"""

import httpx
import respx
from fastapi.testclient import TestClient

from analytics.main import create_app
from conftest import CAMPAIGNS, make_call

INGESTION = "http://ingestion.test"


def _client() -> TestClient:
    """Build an Analytics client pointing at a fake Ingestion."""
    return TestClient(create_app(ingestion_url=INGESTION))


def _mock_ingestion(calls: list[dict]) -> None:
    """Make the fake Ingestion return the given calls plus sample campaigns and no locations.

    Args:
        calls: Call versions to return.
    """
    respx.get(f"{INGESTION}/call-versions").mock(return_value=httpx.Response(200, json=calls))
    respx.get(f"{INGESTION}/campaigns").mock(return_value=httpx.Response(200, json=CAMPAIGNS))
    respx.get(f"{INGESTION}/locations").mock(return_value=httpx.Response(200, json=[]))
    respx.get(f"{INGESTION}/agents").mock(return_value=httpx.Response(200, json=[]))
    respx.get(url__startswith=f"{INGESTION}/conversations/").mock(
        return_value=httpx.Response(404, json={"message": "none", "details": None}))


@respx.mock
def test_history_shape() -> None:
    """A known call gives 200 with call_id and versions in CallVersionView form."""
    _mock_ingestion([
        make_call("c_000113", updated_at="2026-10-16T21:12:26Z", outcome="qualified_lead"),
        make_call("c_000113", updated_at="2026-10-14T21:47:04Z", outcome=None),
    ])
    response = _client().get("/calls/c_000113/history")
    assert response.status_code == 200
    body = response.json()
    assert body["call_id"] == "c_000113"
    assert body["has_conversation"] is False
    assert [v["updated_at"] for v in body["versions"]] == [
        "2026-10-14T21:47:04Z", "2026-10-16T21:12:26Z",
    ]
    assert set(body["versions"][0]) == {"updated_at", "fields", "changed_fields"}
    assert body["versions"][0]["changed_fields"] == []
    assert body["versions"][1]["changed_fields"] == ["Outcome"]
    assert body["versions"][1]["fields"]["Outcome"] == "Qualified lead"
    assert body["versions"][0]["fields"]["Outcome"] == "Unknown / not yet classified"


@respx.mock
def test_unknown_call_is_404_problem() -> None:
    """An ID with no versions gives a 404 Problem with a plain message naming the ID."""
    _mock_ingestion([make_call("c_1")])
    response = _client().get("/calls/c_404/history")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"message", "details"}
    assert "c_404" in body["message"]


@respx.mock
def test_ingestion_down_is_502_problem() -> None:
    """If Ingestion cannot be reached, the answer is 502 with the plain message."""
    for path in ("call-versions", "campaigns", "locations"):
        respx.get(f"{INGESTION}/{path}").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().get("/calls/c_1/history")
    assert response.status_code == 502
    assert response.json()["message"] == (
        "The dashboard can't reach the data right now. Please try again in a minute."
    )


@respx.mock
def test_call_id_with_slash_is_found() -> None:
    """An encoded slash in the ID reaches the lookup as part of the ID."""
    _mock_ingestion([make_call("a/b")])
    response = _client().get("/calls/a%2Fb/history")
    assert response.status_code == 200
    assert response.json()["call_id"] == "a/b"
