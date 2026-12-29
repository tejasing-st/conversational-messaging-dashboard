"""Judge tests with a fake model client (spec 3 task T044; research R9; FR-218 to FR-221)."""

import asyncio
from pathlib import Path

import pytest
from fakes import FakeModelClient, failure, verdict

from ai.budget import Budget
from ai.config import Settings
from ai.judge import AI_COULD_NOT_SCORE, AiOff, JudgeVerdict, judge_summary, run_judge
from ai.store import Store

UPDATED = "2026-10-12T22:06:37Z"


def _call(cid: str, outcome: str = "booked", updated_at: str = UPDATED) -> dict:
    """Build a call version for the judge tests."""
    return {"call_id": cid, "answered": True, "outcome": outcome, "agent_id": "agt_1",
            "duration_seconds": 300, "marketing_channel": "paid_search", "updated_at": updated_at}


class FakeAnalytics:
    """Returns a fixed judge sample."""

    def __init__(self, ids: list[str]) -> None:
        """Store the scripted data."""
        self.sample = [{"call_id": cid, "updated_at": UPDATED, "rule_band": "Good",
                        "agent_type": "human"} for cid in ids]

    async def judge_sample(self) -> list[dict]:
        """Return the scripted sample."""
        return self.sample


class FakeIngestion:
    """Returns calls and conversations for the sample IDs."""

    def __init__(self, ids: list[str]) -> None:
        """Store the scripted data."""
        self.calls = [_call(cid) for cid in ids] + [_call(ids[0], "missed", "2026-10-01T00:00:00Z")]
        self.convs = [{"call_id": cid, "steps": ["greeting", "identify_need", "offer_booking"],
                       "objection_raised": False, "transcript": f"Transcript of {cid}."}
                      for cid in ids]

    async def call_versions(self) -> list[dict]:
        """Return the scripted call versions."""
        return self.calls

    async def conversations(self) -> list[dict]:
        """Return the scripted conversations."""
        return self.convs


def _settings(tmp_path: Path, key: str | None = "sk-test", judge_limit: float = 15.0) -> Settings:
    """Test settings with a key and a temporary database."""
    return Settings(api_key=key, model="claude-sonnet-5-6", analytics_url="http://a",
                    ingestion_url="http://i", db_path=tmp_path / "ai.db", spend_offset_usd=0.0,
                    judge_limit_usd=judge_limit)


def _run(tmp_path, model, ids=("c1", "c2", "c3"), judge_limit=15.0, store=None):
    """Run the judge once with the given fakes."""
    settings = _settings(tmp_path, judge_limit=judge_limit)
    store = store or Store(settings.db_path)
    budget = Budget(store, judge_limit=judge_limit, project_cap=250, offset=0)
    result = asyncio.run(run_judge(settings=settings, store=store, budget=budget, model=model,
                                   analytics=FakeAnalytics(list(ids)),
                                   ingestion=FakeIngestion(list(ids))))
    return result, store


def test_prompt_includes_transcript_steps_and_details(tmp_path) -> None:
    """The prompt carries the transcript, the steps in plain words and the call outcome."""
    model = FakeModelClient()
    _run(tmp_path, model, ids=("c1",))
    request = model.requests[0]
    assert "Transcript of c1." in request["prompt"]
    assert "Greeting → Identify need → Offer booking" in request["prompt"]
    assert "Booked" in request["prompt"]
    assert "Good" in request["system"] and "Poor" in request["system"]
    assert request["output_model"] is JudgeVerdict
    assert request["max_tokens"] == 1000


def test_scored_results_stored_per_call_version(tmp_path) -> None:
    """Each verdict is stored by call + version (latest) with band and reason."""
    result, store = _run(tmp_path, FakeModelClient())
    assert (result.scored_now, result.skipped_cached, result.failed_now) == (3, 0, 0)
    assert result.run_cost_usd == pytest.approx(3 * (1000 * 2 + 100 * 10) / 1e6)
    stored = store.get_results([("c1", UPDATED)])
    assert stored[("c1", UPDATED)].band == "Good"
    assert stored[("c1", UPDATED)].status == "scored"
    assert stored[("c1", UPDATED)].reason == "All key steps happened."
    assert len(store.list_costs()) == 3


@pytest.mark.parametrize("stop", ["refusal", "schema_enforcement_failed", "max_tokens"])
def test_unusable_answer_is_failed(tmp_path, stop) -> None:
    """refusal, schema_enforcement_failed and max_tokens → "AI could not score"; cost logged."""
    result, store = _run(tmp_path, FakeModelClient(lambda s, p: failure(stop)), ids=("c1",))
    assert result.failed_now == 1
    row = store.get_results([("c1", UPDATED)])[("c1", UPDATED)]
    assert row.status == "failed"
    assert row.band is None
    assert row.reason.startswith(AI_COULD_NOT_SCORE)
    assert len(store.list_costs()) == 1


def test_bad_band_is_failed(tmp_path) -> None:
    """A parsed answer with a band outside Good/OK/Poor is failed."""
    model = FakeModelClient(lambda s, p: verdict("Great", "Nice."))
    result, _ = _run(tmp_path, model, ids=("c1",))
    assert result.failed_now == 1


def test_cached_calls_are_skipped(tmp_path) -> None:
    """A second run makes no model call and costs $0."""
    model = FakeModelClient()
    _, store = _run(tmp_path, model)
    second, _ = _run(tmp_path, model, store=store)
    assert (second.scored_now, second.skipped_cached, second.run_cost_usd) == (0, 3, 0)
    assert len(model.requests) == 3


def test_failed_calls_retried_and_replaced(tmp_path) -> None:
    """A failed call is retried next run; its row is replaced, never duplicated."""
    _, store = _run(tmp_path, FakeModelClient(lambda s, p: failure("refusal")), ids=("c1",))
    second, _ = _run(tmp_path, FakeModelClient(), ids=("c1",), store=store)
    assert second.scored_now == 1
    assert store.count_results() == 1
    assert store.get_results([("c1", UPDATED)])[("c1", UPDATED)].status == "scored"


def test_limit_reached_part_way(tmp_path) -> None:
    """When the judge limit is reached no further call is made and the result says so."""
    # Each reservation is ~ (prompt × 1.3) + 1000 output tokens ≈ $0.011 and each call really
    # costs $0.003, so a $0.012 limit lets the first call through and stops the second.
    result, store = _run(tmp_path, FakeModelClient(), ids=("c1", "c2", "c3", "c4", "c5"),
                         judge_limit=0.012)
    assert result.limit_reached is True
    assert result.message
    assert result.scored_now == 1
    assert len(store.list_costs()) == result.scored_now


def test_no_key_raises_ai_off(tmp_path) -> None:
    """With no key the judge refuses to run."""
    settings = _settings(tmp_path, key=None)
    store = Store(settings.db_path)
    with pytest.raises(AiOff):
        asyncio.run(run_judge(settings=settings, store=store,
                              budget=Budget(store, 15, 250, 0), model=FakeModelClient(),
                              analytics=FakeAnalytics(["c1"]), ingestion=FakeIngestion(["c1"])))


def test_summary_lists_verdicts_for_current_sample(tmp_path) -> None:
    """judge-summary returns stored verdicts for the current sample; no agreement math."""
    _, store = _run(tmp_path, FakeModelClient(), ids=("c1", "c2"))
    settings = _settings(tmp_path)
    summary = asyncio.run(judge_summary(settings=settings, store=store,
                                        analytics=FakeAnalytics(["c1", "c2", "c3"])))
    assert summary.ai_enabled and summary.has_run
    assert summary.sample_size == 3
    assert [(v.call_id, v.rule_band, v.status, v.judge_band) for v in summary.verdicts] == [
        ("c1", "Good", "scored", "Good"), ("c2", "Good", "scored", "Good")]
    assert "agreement" not in summary.model_dump()
    assert summary.judge_limit_usd == 15.0


def test_summary_when_ai_off(tmp_path) -> None:
    """With no key the summary says AI is off and never calls Analytics."""
    settings = _settings(tmp_path, key=None)

    class Boom:
        """Fake Analytics client that is always unreachable."""
        async def judge_sample(self):
            """Return the scripted sample."""
            raise AssertionError("should not be called")

    summary = asyncio.run(judge_summary(settings=settings, store=Store(settings.db_path),
                                        analytics=Boom()))
    assert summary.ai_enabled is False
    assert summary.message
