"""Contract test for POST /ai/questions (spec 4 task T021; contracts/ai.md)."""

import httpx
import respx
from fakes import QueueModelClient, failure, parsed_result
from fastapi.testclient import TestClient

from ai.config import Settings
from ai.main import create_app
from ai.model_client import ClaudeUnavailable
from ai.questions import ModelReading, ModelReadings

A = "http://analytics.test"
I = "http://ingestion.test"
KEY = "sk-ant-test-secret-value"
OPTIONS = {"metrics": [{"key": "calls", "label": "Calls", "kind": "count",
                        "denominator_label": None, "description": "Number of calls"}],
           "groupings": [{"key": "none", "label": "No grouping"}], "campaigns": [],
           "channels": [], "locations": [], "agents": [], "agent_types": [], "outcomes": [],
           "data_range": {"start": "2026-10-10", "end": "2026-10-12"},
           "examples": ["a?", "b?", "c?"]}
ANSWER = {"reading": "Calls · all dates", "rows": [], "has_rows": True, "notes": []}
RESULT_KEYS = {"status", "structured", "answer", "notes", "unknown_names", "message", "examples",
               "question", "parts", "cached", "cost_usd"}


def _client(tmp_path, model, key=KEY, offset=0.0) -> TestClient:
    """AI service app with a fake model and mocked backends' URLs."""
    settings = Settings(api_key=key, analytics_url=A, ingestion_url=I,
                        db_path=tmp_path / "ai.db", spend_offset_usd=offset)
    return TestClient(create_app(settings=settings, model_client=model))


def _backends() -> None:
    """Mock data state, options and query."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": 1, "uploaded_at": "2026-12-01T00:00:00Z"}))
    respx.get(f"{A}/query/options").mock(return_value=httpx.Response(200, json=OPTIONS))
    respx.post(f"{A}/query").mock(return_value=httpx.Response(200, json=ANSWER))


def _post(client, question="How many calls?", version_mode="latest"):
    """POST one question."""
    return client.post("/ai/questions", json={"question": question,
                                              "version_mode": version_mode})


@respx.mock
def test_answered_shape_then_cached(tmp_path) -> None:
    """200 with the QuestionResult shape; the repeat is cached at $0 and never shows the key."""
    _backends()
    model = QueueModelClient([parsed_result(
        ModelReadings(questions=[ModelReading(supported=True, metric="calls")]))])
    client = _client(tmp_path, model)
    first = _post(client)
    assert first.status_code == 200
    body = first.json()
    assert set(body) == RESULT_KEYS
    assert body["status"] == "answered" and body["answer"] == ANSWER
    second = _post(client).json()
    assert (second["cached"], second["cost_usd"]) == (True, 0)
    assert KEY not in first.text + str(second)
    costs = client.get("/ai/cost-log").json()
    assert [c["purpose"] for c in costs] == ["question"]


def test_length_is_422(tmp_path) -> None:
    """Over 500 characters: 422 Problem with the length message."""
    response = _post(_client(tmp_path, QueueModelClient([])), question="x" * 501)
    assert response.status_code == 422
    assert response.json()["message"] == "Questions can be up to 500 characters."


@respx.mock
def test_no_key_and_cap_are_409(tmp_path) -> None:
    """No key and the $250 cap both answer 409 with their messages."""
    _backends()
    off = _post(_client(tmp_path, None, key=None))
    assert off.status_code == 409
    assert off.json()["message"] == "AI questions are off. Add a Claude key to turn them on."
    (tmp_path / "cap").mkdir()
    cap = _post(_client(tmp_path / "cap", QueueModelClient([]), offset=250.0))
    assert cap.status_code == 409
    assert cap.json()["message"] == "AI spend has reached the $250 cap. Nothing else will be sent."


@respx.mock
def test_claude_down_is_502(tmp_path) -> None:
    """Claude unreachable: 502 naming Claude."""
    _backends()

    class Down(QueueModelClient):
        """Model client that cannot reach Claude."""

        async def parse(self, **kwargs):
            """Fail like a network error."""
            raise ClaudeUnavailable("APIConnectionError")

    response = _post(_client(tmp_path, Down([])))
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Claude"}


@respx.mock
def test_backends_down_are_502(tmp_path) -> None:
    """Ingestion or Analytics unreachable: 502 naming that service."""
    respx.get(f"{I}/data-state").mock(side_effect=httpx.ConnectError("down"))
    response = _post(_client(tmp_path, QueueModelClient([])))
    assert (response.status_code, response.json()["details"]) == (502, {"service": "Ingestion"})
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": 1, "uploaded_at": "2026-12-01T00:00:00Z"}))
    respx.get(f"{A}/query/options").mock(side_effect=httpx.ConnectError("down"))
    response = _post(_client(tmp_path, QueueModelClient([])))
    assert (response.status_code, response.json()["details"]) == (502, {"service": "Analytics"})


@respx.mock
def test_unreadable_is_200(tmp_path) -> None:
    """A refused answer is 200 with status unreadable."""
    _backends()
    response = _post(_client(tmp_path, QueueModelClient([failure("refusal")])))
    assert response.status_code == 200
    assert response.json()["status"] == "unreadable"
