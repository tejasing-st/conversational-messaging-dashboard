"""Unit tests for the Scoring view and the judge sample (spec 3 task T039; FR-215 to FR-219)."""

import pytest
from conftest import (
    AGENTS,
    ALL_KEY_STEPS,
    SCORING_EXPECTED,
    conversation,
    make_call,
    scoring_calls,
    scoring_conversations,
)

from analytics.models import VersionMode
from analytics.scoring import (
    AI_OFF_MESSAGE,
    AI_UNREACHABLE_MESSAGE,
    JUDGE_NOTE,
    RULES_TEXT,
    compute_scoring_view,
    judge_sample,
)


def _view(summary=None, mode=VersionMode.latest, **kw):
    """Scoring view over the spec 3 fixtures."""
    return compute_scoring_view(kw.get("calls", scoring_calls()),
                                kw.get("conversations", scoring_conversations()),
                                kw.get("agents", AGENTS), mode, summary)


def _summary(verdicts, ai_enabled=True, has_run=True, sample_size=None, message=None):
    """A JudgeSummary as the AI service returns it."""
    return {"ai_enabled": ai_enabled, "has_run": has_run,
            "sample_size": len(verdicts) if sample_size is None else sample_size,
            "verdicts": verdicts, "judge_spend_usd": 0.42, "judge_limit_usd": 15.0,
            "message": message}


def _verdict(call_id, rule_band, judge_band, status="scored", reason="Because."):
    """One stored verdict."""
    return {"call_id": call_id, "updated_at": "2026-10-12T22:06:37Z", "rule_band": rule_band,
            "status": status, "judge_band": judge_band, "reason": reason}


# --- band summaries -------------------------------------------------------------------------

@pytest.mark.parametrize(("label", "key"), [
    ("All agents", "all"), ("Human agents", "human"), ("AI agents", "ai"),
    ("Type unknown", "unknown"),
])
def test_band_summaries(label, key) -> None:
    """Good / OK / Poor / No conversation data counts and shares of answered calls (FR-216)."""
    exp = SCORING_EXPECTED[key]
    summary = next(s for s in _view().summaries if s.label == label)
    assert summary.answered == exp["answered"]
    for name in ("good", "ok", "poor", "no_conversation"):
        figure = getattr(summary, name)
        assert figure.numerator == exp[name]
        assert figure.denominator == exp["answered"]
        assert figure.denominator_label == "answered calls"
        assert figure.confidence.missing_outcome == exp["missing_outcome"]
    assert summary.not_answered == (exp["not_answered"] if key == "all" else None)


def test_summary_order_and_rules_text() -> None:
    """Summaries are All, Human, AI, Type unknown; the rules are explained (FR-217)."""
    view = _view()
    assert [s.label for s in view.summaries] == [
        "All agents", "Human agents", "AI agents", "Type unknown"]
    assert view.rules_text == RULES_TEXT
    assert "Good" in RULES_TEXT and "OK" in RULES_TEXT and "Poor" in RULES_TEXT
    assert view.conversations_loaded is True


def test_all_versions_mode() -> None:
    """All-versions mode counts every version, including unanswered ones as Not answered."""
    view = _view(mode=VersionMode.all)
    assert view.summaries[0].answered == 10
    assert view.summaries[0].not_answered == 2


def test_empty_state() -> None:
    """No calls → has_data false with a message; the judge section is still present."""
    view = _view(calls=[])
    assert view.has_data is False
    assert view.empty_message
    assert view.summaries == []
    assert view.judge.available is False


# --- judge section --------------------------------------------------------------------------

def test_judge_unreachable() -> None:
    """When the AI service cannot be reached the section says so; bands still show."""
    view = _view(None)
    assert view.judge.available is False
    assert view.judge.message == AI_UNREACHABLE_MESSAGE
    assert view.summaries


def test_judge_ai_off() -> None:
    """With no key the section shows the AI-off message."""
    view = _view(_summary([], ai_enabled=False, has_run=False))
    assert view.judge.available is False
    assert view.judge.message == AI_OFF_MESSAGE


def test_judge_not_run_yet() -> None:
    """AI on but no run yet: available, has_run false, no agreement."""
    view = _view(_summary([], has_run=False, sample_size=0))
    assert view.judge.available is True
    assert view.judge.has_run is False
    assert view.judge.agreement is None
    assert view.judge.note == JUDGE_NOTE


def test_judge_agreement_disagreements_and_failures() -> None:
    """Agreement = agreeing ÷ scored; failures are listed and left out of the denominator."""
    verdicts = [
        _verdict("h1", "Good", "Good"),
        _verdict("h2", "OK", "Good", reason="Booked soon after."),
        _verdict("h3", "Poor", "Poor"),
        _verdict("h5", "Poor", None, status="failed", reason="AI could not score: refusal"),
    ]
    judge = _view(_summary(verdicts)).judge
    assert judge.available and judge.has_run
    assert (judge.sample_size, judge.scored, judge.failed) == (4, 3, 1)
    assert (judge.agreement.numerator, judge.agreement.denominator) == (2, 3)
    assert judge.agreement.denominator_label == "calls the judge scored"
    assert judge.agreement.confidence.reason == "Low: based on 3 calls"
    assert [(d.call_id, d.rule_band, d.judge_band, d.reason) for d in judge.disagreements] == [
        ("h2", "OK", "Good", "Booked soon after.")]
    assert [(f.call_id, f.reason) for f in judge.failures] == [
        ("h5", "AI could not score: refusal")]


def test_judge_agreement_confidence_counts_missing_outcomes() -> None:
    """The agreement badge counts empty outcomes among the scored calls."""
    verdicts = [_verdict("h5", "Poor", "Poor"), _verdict("h1", "Good", "Good")]
    judge = _view(_summary(verdicts)).judge
    assert judge.agreement.confidence.missing_outcome == 1


# --- judge sample ---------------------------------------------------------------------------

def _bulk(n_good, n_ok, n_poor, ai_every=0, prefix="c"):
    """Build answered calls and conversations giving the requested band counts."""
    calls, convs = [], []
    plan = ([("booked", ALL_KEY_STEPS)] * n_good + [("not_qualified", ["identify_need", "qualify"])] * n_ok
            + [("not_qualified", ["greeting"])] * n_poor)
    for i, (outcome, steps) in enumerate(plan):
        cid = f"{prefix}{i:04d}"
        agent = "agt_a1" if ai_every and i % ai_every == 0 else "agt_h1"
        calls.append(make_call(cid, outcome=outcome, agent_id=agent))
        convs.append(conversation(cid, steps))
    return calls, convs


def test_sample_balanced_by_band() -> None:
    """100 calls, about a third per band."""
    calls, convs = _bulk(80, 80, 80, ai_every=3)
    sample = judge_sample(calls, convs, AGENTS)
    assert len(sample) == 100
    counts = {b: sum(s.rule_band == b for s in sample) for b in ("Good", "OK", "Poor")}
    assert counts == {"Good": 34, "OK": 33, "Poor": 33}


def test_sample_refills_from_other_bands() -> None:
    """A short band is filled from the others."""
    calls, convs = _bulk(80, 80, 10, ai_every=3)
    sample = judge_sample(calls, convs, AGENTS)
    counts = {b: sum(s.rule_band == b for s in sample) for b in ("Good", "OK", "Poor")}
    assert counts["Poor"] == 10
    assert sum(counts.values()) == 100
    assert abs(counts["Good"] - counts["OK"]) <= 1


def test_sample_includes_at_least_20_ai_calls() -> None:
    """At least 20 AI-agent calls when that many exist, keeping band balance."""
    calls, convs = _bulk(80, 80, 80, ai_every=10)  # 24 AI calls in total
    sample = judge_sample(calls, convs, AGENTS)
    assert sum(s.agent_type == "ai" for s in sample) >= 20
    counts = {b: sum(s.rule_band == b for s in sample) for b in ("Good", "OK", "Poor")}
    assert counts == {"Good": 34, "OK": 33, "Poor": 33}


def test_sample_is_deterministic_and_latest_only() -> None:
    """Same data → same sample; older versions are ignored."""
    calls, convs = _bulk(50, 50, 50, ai_every=4)
    calls.append(make_call("c0001", outcome="booked", updated_at="2026-10-01T00:00:00Z"))
    first = judge_sample(calls, convs, AGENTS)
    assert first == judge_sample(list(reversed(calls)), convs, AGENTS)
    assert len({s.call_id for s in first}) == len(first)
    assert all(s.updated_at == "2026-10-12T22:06:37Z" for s in first)


def test_sample_smaller_than_100_takes_all() -> None:
    """With fewer than 100 eligible calls every one is sampled; no-conversation calls are not."""
    sample = judge_sample(scoring_calls(), scoring_conversations(), AGENTS)
    assert sorted(s.call_id for s in sample) == ["a1", "a2", "h1", "h2", "h3", "h4", "h5", "x1"]
    by_id = {s.call_id: s for s in sample}
    assert by_id["x1"].agent_type is None
    assert by_id["a1"].agent_type == "ai"
    assert by_id["h4"].rule_band == "OK"
