"""Tests for the one-off transcript rewrite (spec 3 T061; FR-206, FR-222; contracts/ai.md).

No test calls the real model: a fake client returns scripted rewrites.
"""

from fakes import FAKE_MODEL, FakeModelClient, failure
from fastapi.testclient import TestClient

from ai.config import Settings
from ai.main import create_app
from ai.model_client import ClaudeUnavailable, ModelResult, ModelUsage
from ai.rewrite import RewrittenTranscript

KEY = "sk-ant-test-secret-value"
ITEMS = [
    {"call_id": "c1", "steps": ["greeting", "identify_need", "offer_booking"],
     "outcome": "booked", "objection_raised": False, "transcript": "Agent: Hi. Caller: AC broke."},
    {"call_id": "c2", "steps": ["greeting", "identify_need", "qualify", "handle_objection"],
     "outcome": "qualified_lead", "objection_raised": True, "transcript": "Agent: Hello."},
]


def rewritten(text: str, input_tokens: int = 500, output_tokens: int = 300) -> ModelResult:
    """A successful rewrite result."""
    return ModelResult(parsed=RewrittenTranscript(transcript=text), stop_reason="end_turn",
                       usage=[ModelUsage(model=FAKE_MODEL, input_tokens=input_tokens,
                                         output_tokens=output_tokens)],
                       model=FAKE_MODEL)


def _client(tmp_path, key: str | None = KEY, model=None, offset: float = 0.0,
            cap: float = 250.0) -> TestClient:
    """Build an AI service client with a fake model and test settings."""
    settings = Settings(api_key=key, model="claude-sonnet-5-6", analytics_url="http://a.test",
                        ingestion_url="http://i.test", db_path=tmp_path / "ai.db",
                        spend_offset_usd=offset, project_cap_usd=cap)
    return TestClient(create_app(settings=settings, model_client=model or FakeModelClient()))


def test_rewrites_each_transcript_and_logs_cost(tmp_path) -> None:
    """Each item is sent once, returned rewritten, and logged with purpose 'rewrite'."""
    fake = FakeModelClient(lambda _s, prompt: rewritten(f"Agent: new text {prompt.count('Step')}"))
    client = _client(tmp_path, model=fake)
    response = client.post("/ai/rewrites", json={"items": ITEMS})
    assert response.status_code == 200
    body = response.json()
    assert [r["call_id"] for r in body["results"]] == ["c1", "c2"]
    assert all(r["status"] == "rewritten" for r in body["results"])
    assert all(r["transcript"].startswith("Agent: new text") for r in body["results"])
    expected = 2 * (500 * 2.0 + 300 * 10.0) / 1_000_000
    assert abs(body["cost_usd"] - expected) < 1e-9
    log = client.get("/ai/cost-log").json()
    assert sorted(e["call_id"] for e in log) == ["c1", "c2"]
    assert {e["purpose"] for e in log} == {"rewrite"}
    assert len(fake.requests) == 2
    assert fake.requests[0]["max_tokens"] == 2000
    assert KEY not in response.text


def test_prompt_names_steps_outcome_and_objection(tmp_path) -> None:
    """The prompt tells the model which steps, outcome and objection to keep."""
    fake = FakeModelClient(lambda _s, _p: rewritten("Agent: ok."))
    _client(tmp_path, model=fake).post("/ai/rewrites", json={"items": ITEMS[1:]})
    prompt = fake.requests[0]["prompt"]
    for words in ("Greeting", "Identify need", "Qualify", "Handle objection",
                  "Qualified lead", "objection: yes", "Agent: Hello."):
        assert words in prompt


def test_result_carries_no_steps_or_outcome(tmp_path) -> None:
    """Only the transcript comes back, so steps and outcome cannot change (FR-206)."""
    fake = FakeModelClient(lambda _s, _p: rewritten("Agent: ok."))
    body = _client(tmp_path, model=fake).post("/ai/rewrites", json={"items": ITEMS}).json()
    for result in body["results"]:
        assert set(result) == {"call_id", "transcript", "status", "reason"}


def test_unusable_answer_keeps_the_original(tmp_path) -> None:
    """A refusal or cut-off answer is reported as failed and the original text is returned."""
    fake = FakeModelClient(lambda _s, _p: failure("refusal"))
    body = _client(tmp_path, model=fake).post("/ai/rewrites", json={"items": ITEMS[:1]}).json()
    result = body["results"][0]
    assert result["status"] == "failed"
    assert result["transcript"] == ITEMS[0]["transcript"]
    assert "declined" in result["reason"]


def test_no_key_is_409(tmp_path) -> None:
    """With no key the rewrite is refused and the model is never called."""
    fake = FakeModelClient()
    response = _client(tmp_path, key=None, model=fake).post("/ai/rewrites", json={"items": ITEMS})
    assert response.status_code == 409
    assert response.json()["message"] == "AI scoring is off. Add a Claude key to turn it on."
    assert fake.requests == []


def test_project_cap_with_offset_blocks_rewrites(tmp_path) -> None:
    """When logged spend plus the offset would pass $250, items are skipped, not sent."""
    fake = FakeModelClient(lambda _s, _p: rewritten("Agent: ok."))
    response = _client(tmp_path, model=fake, offset=249.999).post("/ai/rewrites",
                                                                  json={"items": ITEMS})
    body = response.json()
    assert response.status_code == 200
    assert fake.requests == []
    assert {r["status"] for r in body["results"]} == {"skipped"}
    assert all(r["transcript"] == item["transcript"] for r, item in zip(body["results"], ITEMS))
    assert "$250" in body["message"]
    assert body["cost_usd"] == 0


def test_too_many_items_is_rejected(tmp_path) -> None:
    """More than 120 items is a 422 validation error."""
    items = [{**ITEMS[0], "call_id": f"c{i}"} for i in range(121)]
    assert _client(tmp_path).post("/ai/rewrites", json={"items": items}).status_code == 422


def test_claude_unreachable_is_502(tmp_path) -> None:
    """A connection problem with Claude answers 502 naming Claude."""
    def boom(_s, _p):
        """Fake model call that fails to reach Claude."""
        raise ClaudeUnavailable("APIConnectionError")

    response = _client(tmp_path, model=FakeModelClient(boom)).post("/ai/rewrites",
                                                                   json={"items": ITEMS[:1]})
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Claude"}
