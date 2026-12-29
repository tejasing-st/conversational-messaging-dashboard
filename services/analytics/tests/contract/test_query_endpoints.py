"""Contract tests for GET /query/options and POST /query (spec 4 task T018)."""

import httpx
import respx
from conftest import AGENTS, SPEND_CAMPAIGNS, SPEND_LOCATIONS, spend_calls
from fastapi.testclient import TestClient

from analytics.main import create_app

INGESTION = "http://ingestion.test"
OPTION_KEYS = {"metrics", "groupings", "campaigns", "channels", "locations", "agents",
               "agent_types", "outcomes", "data_range", "examples", "quick_questions",
               "question_groups"}
ANSWER_KEYS = {"question", "reading", "metric_label", "metric_kind", "denominator_label", "rows",
               "has_rows", "empty_message", "data_range", "period", "notes"}


def _client() -> TestClient:
    """Analytics pointed at a fake Ingestion."""
    return TestClient(create_app(ingestion_url=INGESTION))


def _mock(calls=None) -> None:
    """Fake Ingestion data."""
    for path, body in (("call-versions", spend_calls() if calls is None else calls),
                       ("campaigns", SPEND_CAMPAIGNS), ("locations", SPEND_LOCATIONS),
                       ("conversations", []), ("agents", AGENTS)):
        respx.get(f"{INGESTION}/{path}").mock(return_value=httpx.Response(200, json=body))


@respx.mock
def test_options_shape() -> None:
    """Options list every allowed field, known names and 3 examples."""
    _mock()
    body = _client().get("/query/options").json()
    assert set(body) == OPTION_KEYS
    assert len(body["examples"]) == 3
    assert {"key": "cmp_paid", "label": "Paid Search"} in body["campaigns"]
    assert {"key": "social", "label": "Social"} in body["channels"]
    assert body["data_range"] == {"start": "2026-10-10", "end": "2026-10-12"}
    assert any(m["key"] == "booking_rate" and m["kind"] == "percent" for m in body["metrics"])


@respx.mock
def test_options_serve_ready_made_questions() -> None:
    """Options carry the one-click and browse lists, so the Ask page only renders them.

    Quick questions put the 3 examples first, then the extras, at most 6, no repeats. The
    browse list has 7 topics and 42 questions, each topic named and non-empty.
    """
    _mock()
    body = _client().get("/query/options").json()
    quick = body["quick_questions"]
    assert quick[:3] == body["examples"]
    assert len(quick) == 6 and len(set(quick)) == 6
    groups = body["question_groups"]
    assert [g["topic"] for g in groups] == [
        "Calls and answering", "Bookings and leads", "Revenue", "Spend and return", "Agents",
        "Call quality", "Trends"]
    questions = [q for g in groups for q in g["questions"]]
    assert len(questions) == 42 and len(set(questions)) == 42
    assert all(g["questions"] for g in groups)


@respx.mock
def test_options_with_no_data() -> None:
    """With nothing loaded the name lists are empty and the range is null."""
    for path in ("call-versions", "campaigns", "locations", "conversations", "agents"):
        respx.get(f"{INGESTION}/{path}").mock(return_value=httpx.Response(200, json=[]))
    body = _client().get("/query/options").json()
    assert body["campaigns"] == [] and body["data_range"] is None
    assert len(body["metrics"]) == 19


@respx.mock
def test_query_shape() -> None:
    """POST /query returns the QueryAnswer shape."""
    _mock()
    resp = _client().post("/query", json={"metric": "answer_rate", "group_by": "channel"})
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == ANSWER_KEYS
    assert body["rows"][0]["value"]["denominator_label"] == "calls"


@respx.mock
def test_query_422_names_the_field() -> None:
    """Unknown metric or filter key is a 422 Problem naming the field."""
    _mock()
    bad = _client().post("/query", json={"metric": "happiness"})
    assert bad.status_code == 422 and "metric" in bad.json()["message"]
    unknown = _client().post("/query", json={"metric": "calls",
                                             "filters": {"locations": ["loc_zzz"]}})
    assert unknown.status_code == 422
    assert unknown.json()["details"]["fields"] == ["locations"]


@respx.mock
def test_query_502_when_ingestion_down() -> None:
    """Ingestion unreachable gives 502 naming Ingestion."""
    respx.get(f"{INGESTION}/call-versions").mock(side_effect=httpx.ConnectError("down"))
    for path in ("campaigns", "locations", "conversations", "agents"):
        respx.get(f"{INGESTION}/{path}").mock(return_value=httpx.Response(200, json=[]))
    resp = _client().post("/query", json={"metric": "calls"})
    assert resp.status_code == 502
    assert resp.json()["details"] == {"service": "Ingestion"}
