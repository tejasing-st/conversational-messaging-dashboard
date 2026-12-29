"""Speed check for the AI spend report (spec 4 task T062; SC-303)."""

import time

from ai.config import Settings
from ai.spend_report import build_report, render_markdown
from ai.store import Store

LIMIT_SECONDS = 0.5
PURPOSES = ["judge", "rewrite", "question", "insights", "call_summary"]


def test_report_with_1000_rows_is_fast(tmp_path) -> None:
    """Building and rendering the report over 1,000 log rows takes under 0.5 s."""
    store = Store(tmp_path / "ai.db")
    with store._connect() as conn:
        conn.executemany(
            "INSERT INTO cost_log (at, model, purpose, input_tokens, output_tokens, cost_usd,"
            " call_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [("2026-12-29T00:00:00Z", "claude-sonnet-5-6", PURPOSES[i % 5], 1000, 100, 0.003,
              None) for i in range(1000)])
    settings = Settings(api_key=None, db_path=tmp_path / "ai.db")
    started = time.perf_counter()
    report = build_report(store, settings)
    render_markdown(report)
    elapsed = time.perf_counter() - started
    assert sum(r.calls for r in report.by_purpose) == 1000
    assert elapsed < LIMIT_SECONDS, f"{elapsed:.3f}s"
