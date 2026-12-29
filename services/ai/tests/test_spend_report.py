"""AI spend report: totals, breakdowns and markdown (spec 4 task T032; research R11)."""

import pytest

from ai.config import Settings
from ai.spend_report import build_report, render_markdown
from ai.store import Store

KEY = "sk-ant-test-secret-value"


def _store(tmp_path):
    """A store with no rows."""
    return Store(tmp_path / "ai.db")


def _settings(tmp_path, offset=0.0):
    """Settings with a key and an outside-spend offset."""
    return Settings(api_key=KEY, db_path=tmp_path / "ai.db", spend_offset_usd=offset)


def _fill(store):
    """Log costs whose sum only rounds right at full precision."""
    for _ in range(3):
        store.add_cost("claude-sonnet-5-6", "judge", 1000, 100, 0.0033333, "c1")
    store.add_cost("claude-sonnet-5-6", "question", 2000, 200, 0.006, None)
    store.add_cost("claude-opus-5-6", "rewrite", 4000, 900, 0.034, None)


def test_totals_round_once_at_full_precision(tmp_path) -> None:
    """Logged, outside, total, cap and left; costs summed at full precision, rounded once."""
    store = _store(tmp_path)
    _fill(store)
    report = build_report(store, _settings(tmp_path, offset=1.234))
    assert report.logged_usd == 0.05  # 0.0099999 + 0.006 + 0.034 = 0.0499999
    assert report.outside_usd == 1.234
    assert report.total_usd == pytest.approx(1.28)
    assert report.cap_usd == 250
    assert report.left_usd == pytest.approx(248.72)


def test_left_is_floored_at_zero(tmp_path) -> None:
    """Spend over the cap leaves $0.00, never a negative amount."""
    report = build_report(_store(tmp_path), _settings(tmp_path, offset=260.0))
    assert report.left_usd == 0


def test_by_purpose_lists_all_five_in_order_with_zeros(tmp_path) -> None:
    """Judge, rewrite, question, insights, call summary; zeros where unused."""
    store = _store(tmp_path)
    _fill(store)
    rows = build_report(store, _settings(tmp_path)).by_purpose
    assert [(r.key, r.label) for r in rows] == [
        ("judge", "AI judge"), ("rewrite", "Transcript rewrite"), ("question", "Questions"),
        ("insights", "AI takeaways"), ("call_summary", "Call summaries")]
    judge = rows[0]
    assert (judge.calls, judge.input_tokens, judge.output_tokens, judge.cost_usd) == (
        3, 3000, 300, 0.01)
    assert (rows[3].calls, rows[3].cost_usd) == (0, 0)


def test_by_model_is_cost_descending(tmp_path) -> None:
    """Models are listed by cost, highest first."""
    store = _store(tmp_path)
    _fill(store)
    rows = build_report(store, _settings(tmp_path)).by_model
    assert [r.key for r in rows] == ["claude-opus-5-6", "claude-sonnet-5-6"]
    assert rows[1].calls == 4 and rows[1].label == "claude-sonnet-5-6"


def test_recent_holds_the_20_newest(tmp_path) -> None:
    """Only the 20 newest entries, newest first."""
    store = _store(tmp_path)
    for i in range(25):
        store.add_cost("claude-sonnet-5-6", "question", i, 0, 0.001, None)
    recent = build_report(store, _settings(tmp_path)).recent
    assert len(recent) == 20 and recent[0].input_tokens == 24


def test_recent_entries_carry_the_purpose_label(tmp_path) -> None:
    """Each recent entry has its plain purpose label, so the UI shows it as given."""
    store = _store(tmp_path)
    store.add_cost("claude-sonnet-5-6", "insights", 1, 0, 0.001, None)
    store.add_cost("claude-sonnet-5-6", "something_new", 1, 0, 0.001, None)
    recent = build_report(store, _settings(tmp_path)).recent
    assert [(r.purpose, r.purpose_label) for r in recent] == [
        ("something_new", "something_new"), ("insights", "AI takeaways")]
    assert recent[1].model_dump()["purpose_label"] == "AI takeaways"


def test_empty_log(tmp_path) -> None:
    """No calls: $0.00 spent and $250.00 left."""
    report = build_report(_store(tmp_path), _settings(tmp_path))
    assert (report.logged_usd, report.total_usd, report.left_usd) == (0, 0, 250)
    assert report.by_model == [] and report.recent == []
    text = render_markdown(report)
    assert "$0.00" in text and "$250.00" in text


def test_markdown_order_and_figures_match_json(tmp_path) -> None:
    """Title, as-of, totals, by purpose, by model; every figure to the cent; no key."""
    store = _store(tmp_path)
    _fill(store)
    report = build_report(store, _settings(tmp_path, offset=1.234))
    text = render_markdown(report)
    positions = [text.index(s) for s in ("# AI spend", "As of", "Logged by the app",
                                         "## By purpose", "## By model")]
    assert positions == sorted(positions)
    for figure in ("$0.05", "$1.23", "$1.28", "$250.00", "$248.72", "$0.01", "$0.03"):
        assert figure in text
    assert "| Call summaries | 0 | 0 | 0 | $0.00 |" in text
    assert KEY not in text and KEY not in report.model_dump_json()
