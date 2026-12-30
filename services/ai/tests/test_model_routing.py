"""Per-purpose model routing and AI quality logging (constitution v1.1.0 V and IX).

Bulk, simple work (call summaries, transcript rewrites, question readings) runs on the cheapest
model; the judge and takeaways stay on Sonnet. Every logged call also records the prompt
version, how long the call took and how it ended.
"""

import asyncio
import sqlite3

from fakes import FakeModelClient, QueueModelClient, failure, parsed_result, verdict
from pydantic import BaseModel

from ai.budget import Budget
from ai.config import DEFAULT_MODELS, HAIKU, SONNET, Settings, load_settings
from ai.feature_call import FEATURES, call_model
from ai.model_client import FALLBACK_BETA, request_options
from ai.spend_report import build_report, render_markdown
from ai.store import Store


class Out(BaseModel):
    """Tiny output model for the tests."""

    text: str


def test_default_models_send_bulk_work_to_haiku(tmp_path) -> None:
    """Summaries, rewrites and question readings default to Haiku; judge and takeaways to Sonnet."""
    settings = load_settings({}, env_file=tmp_path / "none.env")
    assert settings.model_for("call_summary") == HAIKU
    assert settings.model_for("rewrite") == HAIKU
    assert settings.model_for("question") == HAIKU
    assert settings.model_for("judge") == SONNET
    assert settings.model_for("insights") == SONNET
    assert set(DEFAULT_MODELS) == {"call_summary", "rewrite", "question", "judge", "insights"}


def test_unknown_purpose_uses_the_main_model(tmp_path) -> None:
    """A purpose with no entry uses the main model (Sonnet unless AI_MODEL says otherwise)."""
    settings = load_settings({}, env_file=tmp_path / "none.env")
    assert settings.model_for("eval") == SONNET


def test_ai_model_overrides_every_purpose(tmp_path) -> None:
    """AI_MODEL alone sets one model for every purpose (the old single-model behaviour)."""
    settings = load_settings({"AI_MODEL": "claude-opus-5-6"}, env_file=tmp_path / "none.env")
    assert {settings.model_for(p) for p in DEFAULT_MODELS} == {"claude-opus-5-6"}


def test_per_purpose_variable_wins(tmp_path) -> None:
    """AI_MODEL_<PURPOSE> sets one purpose and wins over AI_MODEL."""
    settings = load_settings({"AI_MODEL": SONNET, "AI_MODEL_CALL_SUMMARY": HAIKU},
                             env_file=tmp_path / "none.env")
    assert settings.model_for("call_summary") == HAIKU
    assert settings.model_for("question") == SONNET


def test_per_purpose_variable_from_env_file(tmp_path) -> None:
    """Per-purpose models can come from the .env file too."""
    env_file = tmp_path / ".env"
    env_file.write_text("AI_MODEL_JUDGE=claude-haiku-5-5\n")
    settings = load_settings({}, env_file=env_file)
    assert settings.model_for("judge") == HAIKU


def test_haiku_requests_skip_server_side_fallback() -> None:
    """Haiku has no server-side refusal fallback, so its requests send neither the beta nor
    `fallbacks`; Sonnet requests keep both."""
    assert request_options(HAIKU) == {}
    assert request_options(SONNET) == {"betas": [FALLBACK_BETA], "fallbacks": "default"}


def _setup(tmp_path):
    """Settings, store and budget for one test."""
    settings = Settings(api_key="sk-ant-test", db_path=tmp_path / "ai.db")
    store = Store(settings.db_path)
    budget = Budget(store, settings.judge_limit_usd, settings.project_cap_usd, 0.0)
    return settings, store, budget


def test_feature_call_uses_the_purpose_model_and_logs_quality(tmp_path) -> None:
    """call_model asks for the purpose's model and logs prompt version, latency and stop reason."""
    settings, store, budget = _setup(tmp_path)
    model = QueueModelClient([parsed_result(Out(text="hi"), model=HAIKU)])
    asyncio.run(call_model(settings=settings, budget=budget, model=model,
                           feature=FEATURES["call_summary"], system="sys", prompt="hello",
                           output_model=Out, max_tokens=500, prompt_version="summary-v9"))
    assert model.requests[0]["model"] == HAIKU
    row = store.list_costs()[0]
    assert (row.model, row.purpose, row.prompt_version, row.stop_reason) == (
        HAIKU, "call_summary", "summary-v9", "end_turn")
    assert row.latency_ms is not None and row.latency_ms >= 0


def test_unusable_answer_is_logged_with_its_stop_reason(tmp_path) -> None:
    """A refusal is still logged, with stop_reason "refusal", so failure rates can be counted."""
    settings, store, budget = _setup(tmp_path)
    model = QueueModelClient([failure("refusal")])
    asyncio.run(call_model(settings=settings, budget=budget, model=model,
                           feature=FEATURES["question"], system="sys", prompt="hello",
                           output_model=Out, max_tokens=500, prompt_version="question-v1"))
    assert store.list_costs()[0].stop_reason == "refusal"


def test_old_cost_log_gains_the_new_columns(tmp_path) -> None:
    """An ai.db made before these columns existed is upgraded in place; old rows keep NULLs."""
    db = tmp_path / "ai.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE cost_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL,"
                 " model TEXT NOT NULL, purpose TEXT NOT NULL, input_tokens INTEGER NOT NULL,"
                 " output_tokens INTEGER NOT NULL, cost_usd REAL NOT NULL, call_id TEXT)")
    conn.execute("INSERT INTO cost_log (at, model, purpose, input_tokens, output_tokens,"
                 " cost_usd) VALUES ('2026-12-28T00:00:00Z', 'claude-sonnet-5-6', 'judge', 1, 1,"
                 " 0.5)")
    conn.commit()
    conn.close()
    store = Store(db)
    old = store.list_costs()[0]
    assert (old.prompt_version, old.latency_ms, old.stop_reason) == (None, None, None)
    assert store.spend() == 0.5


def test_judge_uses_the_judge_model(tmp_path) -> None:
    """The judge asks for the judge purpose's model."""
    from test_judge import FakeAnalytics, FakeIngestion

    from ai.judge import run_judge

    model = FakeModelClient(lambda _s, _p: verdict("Good", "Fine."))
    settings = Settings(api_key="sk-ant-test", db_path=tmp_path / "ai.db",
                        models={"judge": "claude-test-judge"})
    store = Store(settings.db_path)
    budget = Budget(store, 15.0, 250.0, 0.0)
    asyncio.run(run_judge(settings=settings, store=store, budget=budget, model=model,
                          analytics=FakeAnalytics(["c1"]), ingestion=FakeIngestion(["c1"])))
    assert model.requests and {r["model"] for r in model.requests} == {"claude-test-judge"}
    row = store.list_costs()[0]
    assert row.prompt_version and row.stop_reason == "end_turn"


def test_spend_report_lists_quality_by_purpose(tmp_path) -> None:
    """The report shows, per purpose, unusable answers, average seconds and prompt versions."""
    settings, store, _ = _setup(tmp_path)
    store.add_cost(HAIKU, "call_summary", 100, 50, 0.01, None, prompt_version="summary-v2",
                   latency_ms=1200, stop_reason="end_turn")
    store.add_cost(HAIKU, "call_summary", 100, 0, 0.01, None, prompt_version="summary-v2",
                   latency_ms=800, stop_reason="refusal")
    store.add_cost(SONNET, "judge", 100, 50, 0.01, None)  # logged before quality columns
    report = build_report(store, settings)
    rows = {q.key: q for q in report.quality}
    summary = rows["call_summary"]
    assert (summary.calls, summary.unusable, summary.avg_seconds) == (2, 1, 1.0)
    assert summary.prompt_versions == ["summary-v2"]
    assert rows["judge"].avg_seconds is None
    text = render_markdown(report)
    assert "## Answer quality by purpose" in text
    assert "summary-v2" in text


def test_status_lists_the_model_per_purpose(tmp_path) -> None:
    """GET /ai/status shows which model each purpose uses (never the key)."""
    from fastapi.testclient import TestClient

    from ai.main import create_app

    settings = Settings(api_key=None, db_path=tmp_path / "ai.db")
    body = TestClient(create_app(settings=settings, model_client=None)).get("/ai/status").json()
    assert body["models"] == DEFAULT_MODELS
