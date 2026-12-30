"""Golden eval set and runner (constitution IX; spec 4 FR-327).

The runner sends each golden case through the same prompts the features use, once per model,
logs every call under purpose "eval" (inside the $250 cap) and grades the answers with plain
code. Tests use fakes only: no test calls the real model.
"""

import asyncio

from fakes import QueueModelClient, failure, parsed_result
from fastapi.testclient import TestClient

from ai.budget import Budget
from ai.config import HAIKU, SONNET, Settings
from ai.evals import grade_judge, grade_question, grade_summary, load_golden, run_evals
from ai.judge import JudgeVerdict
from ai.main import create_app
from ai.questions import ModelReading, ModelReadings
from ai.store import Store
from ai.summaries import ModelSummary

OPTIONS = {"metrics": [{"key": "booking_rate", "label": "Booking rate", "description": ""}],
           "groupings": [{"key": "none", "label": "None"}, {"key": "channel", "label": "Channel"}],
           "campaigns": [], "channels": [], "locations": [], "agent_types": [], "outcomes": [],
           "examples": [], "data_range": {"start": "2026-08-31", "end": "2026-10-29"}}
GOLDEN = {
    "question": [{"question": "Which channel books best?",
                  "expect": {"supported": True, "metric": "booking_rate", "group_by": "channel"}},
                 {"question": "What's the weather?", "expect": {"supported": False}}],
    "call_summary": ["c_1"],
    "judge": [{"call_id": "c_1", "band": "Good"}],
    "insights": [],
}


def test_golden_file_has_every_purpose() -> None:
    """The shipped golden set covers questions, summaries, judge and takeaways."""
    golden = load_golden()
    assert len(golden["question"]) >= 8
    assert any(not case["expect"]["supported"] for case in golden["question"])
    assert len(golden["call_summary"]) >= 4
    assert {case["band"] for case in golden["judge"]} == {"Good", "OK", "Poor"}
    assert set(golden["insights"]) >= {"dashboard", "spend"}


def test_grade_question() -> None:
    """Right metric and grouping pass; wrong grouping, a refusal or a wrong count fail."""
    def one(**kw):
        """A single reading wrapped as the model returns it."""
        return ModelReadings(questions=[ModelReading(**kw)])

    expect = {"supported": True, "metric": "booking_rate", "group_by": "channel"}
    good = one(supported=True, metric="booking_rate", group_by="channel")
    assert grade_question(good, expect)
    assert not grade_question(one(supported=True, metric="booking_rate"), expect)
    assert not grade_question(one(supported=False, reason="no"), expect)
    assert grade_question(one(supported=False, reason="no"), {"supported": False})
    assert not grade_question(None, expect)
    two = ModelReadings(questions=[*good.questions, ModelReading(supported=False, reason="no")])
    assert not grade_question(two, expect)  # one question read as two
    assert grade_question(two, [expect, {"supported": False}])


def test_grade_summary_and_judge() -> None:
    """A summary needs text plus both lists; a verdict must match the labelled band."""
    assert grade_summary(ModelSummary(summary="Booked.", went_well=["a"], could_be_better=["b"]))
    assert not grade_summary(ModelSummary(summary="Booked.", went_well=[], could_be_better=["b"]))
    assert not grade_summary(None)
    assert grade_judge(JudgeVerdict(band="OK", reason="r"), "OK")
    assert not grade_judge(JudgeVerdict(band="Good", reason="r"), "OK")


class FakeAnalytics:
    """Query options only."""

    async def query_options(self) -> dict:
        """Return the fixed options."""
        return OPTIONS


class FakeIngestion:
    """One call with a conversation and no agents."""

    async def call_versions(self, call_id: str | None = None) -> list[dict]:
        """One version of c_1."""
        return [{"call_id": "c_1", "updated_at": "2026-10-13T09:00:00Z", "answered": True,
                 "outcome": "booked", "agent_id": None, "duration_seconds": 200,
                 "marketing_channel": "paid_search", "started_at": "2026-10-13T08:55:00Z"}]

    async def conversation(self, call_id: str) -> dict:
        """The call's conversation."""
        return {"call_id": call_id, "steps": ["greeting", "offer_booking"],
                "objection_raised": False, "transcript": "Hello, booked for Tuesday."}

    async def agents(self) -> list[dict]:
        """No agents."""
        return []


def test_run_evals_grades_each_model_and_logs_eval_spend(tmp_path) -> None:
    """Each case runs once per model; results are graded and every call is logged as "eval"."""
    settings = Settings(api_key="sk-ant-test", db_path=tmp_path / "ai.db")
    store = Store(settings.db_path)
    budget = Budget(store, 15.0, 250.0, 0.0)
    good_reading = ModelReadings(questions=[
        ModelReading(supported=True, metric="booking_rate", group_by="channel")])
    refusal = ModelReadings(questions=[
        ModelReading(supported=False, reason="Weather isn't in the data.")])
    summary = ModelSummary(summary="Booked.", went_well=["Quick"], could_be_better=["Price"])
    per_model = [parsed_result(good_reading), parsed_result(refusal), parsed_result(summary),
                 parsed_result(JudgeVerdict(band="Good", reason="ok"))]
    haiku_run = [parsed_result(good_reading), failure("refusal"), parsed_result(summary),
                 parsed_result(JudgeVerdict(band="Poor", reason="no"))]
    model = QueueModelClient(haiku_run + per_model)
    report = asyncio.run(run_evals(settings=settings, budget=budget, model=model,
                                   analytics=FakeAnalytics(), ingestion=FakeIngestion(),
                                   models=[HAIKU, SONNET], golden=GOLDEN))
    assert [r["model"] for r in model.requests] == [HAIKU] * 4 + [SONNET] * 4
    rows = {(r.model, r.purpose): (r.cases, r.passed) for r in report.rows}
    assert rows[(HAIKU, "question")] == (2, 1)
    assert rows[(HAIKU, "judge")] == (1, 0)
    assert rows[(SONNET, "question")] == (2, 2)
    assert rows[(SONNET, "call_summary")] == (1, 1)
    assert {row.purpose for row in store.list_costs()} == {"eval"}
    assert len(store.list_costs()) == 8
    assert report.total_cost_usd > 0
    assert all(row.prompt_version for row in store.list_costs())


def test_eval_route_needs_a_key_and_known_models(tmp_path) -> None:
    """POST /ai/evals: 409 with no key; 422 for a model missing from the price table."""
    no_key = TestClient(create_app(settings=Settings(api_key=None, db_path=tmp_path / "a.db"),
                                   model_client=None))
    assert no_key.post("/ai/evals", json={"models": [HAIKU]}).status_code == 409
    keyed = TestClient(create_app(settings=Settings(api_key="sk-ant-test",
                                                    db_path=tmp_path / "b.db"),
                                  model_client=QueueModelClient([])))
    assert keyed.post("/ai/evals", json={"models": ["claude-made-up"]}).status_code == 422


def test_eval_spend_has_a_plain_label(tmp_path) -> None:
    """Eval calls show as "Model evaluation" after the five fixed purposes on the spend report."""
    from ai.spend_report import build_report

    settings = Settings(api_key=None, db_path=tmp_path / "ai.db")
    store = Store(settings.db_path)
    store.add_cost(HAIKU, "eval", 10, 10, 0.01, None)
    report = build_report(store, settings)
    assert [r.label for r in report.by_purpose][-1] == "Model evaluation"
    assert len(report.by_purpose) == 6
    assert report.recent[0].purpose_label == "Model evaluation"
