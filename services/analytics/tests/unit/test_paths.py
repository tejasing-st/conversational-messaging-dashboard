"""Unit tests for the Paths view (spec 3 task T030; FR-210 to FR-214, data-model.md)."""

import pytest
from conftest import AGENTS, scoring_calls, scoring_conversations

from analytics.models import AgentTypeFilter, VersionMode
from analytics.paths import MIN_CALLS, compute_paths_view

FULL = "Greeting → Identify need → Qualify → Confirm details → Offer booking → Wrap up"


def _view(agent_type=AgentTypeFilter.all, min_calls=2, mode=VersionMode.latest, **kw):
    """Paths view over the spec 3 fixtures with a small threshold so paths get their own rows."""
    return compute_paths_view(kw.get("calls", scoring_calls()),
                              kw.get("conversations", scoring_conversations()),
                              kw.get("agents", AGENTS), mode, agent_type, min_calls=min_calls)


def test_threshold_is_30() -> None:
    """The page threshold is 30 answered calls (FR-211)."""
    assert MIN_CALLS == 30
    view = _view(min_calls=MIN_CALLS)
    assert view.min_calls == 30
    assert [r.kind for r in view.paths] == ["other_paths", "no_conversation"]


def test_rows_labels_sort_and_grouping() -> None:
    """Paths sort by booking rate; Other paths and No conversation data come last."""
    view = _view()
    assert [(r.kind, r.label, r.answered, r.bookings) for r in view.paths] == [
        ("path", FULL, 2, 2),
        ("path", "Greeting", 2, 0),
        ("other_paths", "Other paths", 4, 1),
        ("no_conversation", "No conversation data", 1, 1),
    ]
    assert view.paths[0].steps == FULL.split(" → ")
    assert view.paths[2].steps == [] and view.paths[3].steps == []


def test_row_calls_add_up_to_answered_calls() -> None:
    """Every answered call is in exactly one row (FR-212)."""
    view = _view()
    assert sum(r.answered for r in view.paths) == view.overall_booking_rate.denominator == 9


def test_difference_in_points() -> None:
    """Difference = path booking rate − overall booking rate, in percentage points."""
    view = _view()
    assert view.overall_booking_rate.value == pytest.approx(4 / 9)
    assert view.paths[0].difference_points == pytest.approx((1 - 4 / 9) * 100)
    assert view.paths[1].difference_points == pytest.approx((0 - 4 / 9) * 100)
    assert view.paths[2].difference_points == pytest.approx((0.25 - 4 / 9) * 100)
    assert view.paths[3].difference_points is None


def test_booking_rate_figure_and_confidence() -> None:
    """Each path's booking rate states its calls and carries confidence."""
    rate = _view().paths[0].booking_rate
    assert (rate.numerator, rate.denominator, rate.denominator_label) == (2, 2, "answered calls")
    assert rate.confidence.reason == "Low: based on 2 calls"


def test_ties_sort_by_calls_then_label() -> None:
    """Equal booking rates sort by calls high to low before label."""
    convs = scoring_conversations()
    for c in convs:  # h2, h3, a2 share a 0%-booked path with 3 calls; "Greeting" has 2
        if c["call_id"] in ("h2", "h3", "a2"):
            c["steps"] = ["greeting", "identify_need", "wrap_up"]
    labels = [r.label for r in _view(conversations=convs).paths if r.kind == "path"]
    assert labels == [FULL, "Greeting → Identify need → Wrap up", "Greeting"]


def test_step_with_and_without() -> None:
    """Each of the eight steps has the booking rate with it and without it (FR-213)."""
    steps = {s.step: s for s in _view().steps}
    assert len(steps) == 8
    assert (steps["Offer booking"].with_step.numerator,
            steps["Offer booking"].with_step.denominator) == (3, 3)
    assert (steps["Offer booking"].without_step.numerator,
            steps["Offer booking"].without_step.denominator) == (0, 5)
    assert (steps["Qualify"].with_step.numerator, steps["Qualify"].with_step.denominator) == (3, 5)
    assert steps["Greeting"].without_step.value is None
    assert steps["Greeting"].without_step.confidence is None


def test_agent_type_filter_recomputes_overall() -> None:
    """Human and AI filters count only that type's calls (FR-214)."""
    human = _view(AgentTypeFilter.human)
    assert human.agent_type == AgentTypeFilter.human
    assert (human.overall_booking_rate.numerator, human.overall_booking_rate.denominator) == (2, 5)
    assert sum(r.answered for r in human.paths) == 5
    ai = _view(AgentTypeFilter.ai)
    assert (ai.overall_booking_rate.numerator, ai.overall_booking_rate.denominator) == (2, 3)


def test_no_conversations_loaded() -> None:
    """Without conversations every answered call is in No conversation data."""
    view = _view(conversations=[])
    assert view.conversations_loaded is False
    assert [(r.kind, r.answered) for r in view.paths] == [("no_conversation", 9)]


def test_all_versions_counts_each_version() -> None:
    """All-versions mode counts h3's older version too."""
    view = _view(mode=VersionMode.all)
    assert view.overall_booking_rate.denominator == 10
    assert view.overall_booking_rate.numerator == 5


def test_empty_state() -> None:
    """No calls → has_data false with a plain message."""
    view = _view(calls=[])
    assert view.has_data is False
    assert view.empty_message
    assert view.paths == [] and view.steps == []
