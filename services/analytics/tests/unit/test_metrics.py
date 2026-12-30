"""Tests for every metric in data-model.md "Derived metrics" (T042).

Rules: spec FR-011 to FR-017, FR-020a, FR-022. Owner decision: the outcome breakdown always
lists all six outcomes in a fixed order.
"""

import pytest

from analytics.metrics import compute_summary
from conftest import CAMPAIGNS, make_call

OUTCOME_LABELS = [
    "Booked", "Qualified lead", "Not qualified", "Missed", "Voicemail",
    "Unknown / not yet classified",
]


@pytest.fixture
def five_calls() -> list[dict]:
    """Five calls covering every kind of outcome, revenue and day."""
    return [
        make_call("c_1", outcome="booked", revenue_usd=200.0, answered=True,
                  duration_seconds=300, started_at="2026-10-12T23:59:00Z"),
        make_call("c_2", outcome="booked", revenue_usd=100.0, answered=True,
                  duration_seconds=100, started_at="2026-10-12T10:00:00Z"),
        make_call("c_3", outcome="missed", revenue_usd=None, answered=False,
                  duration_seconds=20, started_at="2026-10-15T01:00:00Z"),
        make_call("c_4", outcome=None, revenue_usd=None, answered=True,
                  duration_seconds=60, started_at="2026-10-13T00:00:01Z"),
        make_call("c_5", outcome="qualified_lead", revenue_usd=50.0, answered=True,
                  duration_seconds=20, started_at="2026-10-15T23:00:00+02:00"),
    ]


def test_total_calls(five_calls) -> None:
    """Total calls counts every call, whatever its outcome (FR-011, FR-012)."""
    summary = compute_summary(five_calls, CAMPAIGNS)
    assert summary.has_data is True
    assert summary.total_calls == 5


def test_answer_rate_with_numerator_and_denominator(five_calls) -> None:
    """Answer rate = answered ÷ all calls, with the parts for the caption (FR-013, FR-022)."""
    rate = compute_summary(five_calls, CAMPAIGNS).answer_rate
    assert rate.value == pytest.approx(0.8)
    assert (rate.numerator, rate.denominator, rate.denominator_label) == (4, 5, "calls")
    assert rate.note is None


def test_booking_rate_divides_booked_by_answered_calls(five_calls) -> None:
    """Booking rate = booked ÷ answered calls, with the parts for the caption (FR-012a, FR-022)."""
    rate = compute_summary(five_calls, CAMPAIGNS).booking_rate
    assert rate.value == pytest.approx(0.5)
    assert (rate.numerator, rate.denominator, rate.denominator_label) == (
        2, 4, "answered calls",
    )
    assert rate.note is None


def test_booking_rate_ignores_booked_calls_marked_not_answered() -> None:
    """A booked call that is not answered isn't counted, so the rate stays within answered calls."""
    calls = [make_call("c_1", outcome="booked", answered=False),
             make_call("c_2", outcome="booked", answered=True),
             make_call("c_3", outcome="not_qualified", answered=True)]
    rate = compute_summary(calls, CAMPAIGNS).booking_rate
    assert (rate.numerator, rate.denominator) == (1, 2)


def test_no_answered_calls_gives_empty_booking_rate_with_note() -> None:
    """With calls but none answered, booking rate is empty with a note, not 0% (FR-022)."""
    calls = [make_call("c_1", outcome="missed", answered=False, revenue_usd=None)]
    rate = compute_summary(calls, CAMPAIGNS).booking_rate
    assert rate.value is None
    assert rate.denominator == 0
    assert rate.note == "No answered calls yet"


def test_outcome_breakdown_lists_all_outcomes_in_fixed_order(five_calls) -> None:
    """All six outcomes appear with display names, zero counts included (FR-014, FR-020a)."""
    breakdown = compute_summary(five_calls, CAMPAIGNS).outcome_breakdown
    assert [b.label for b in breakdown] == OUTCOME_LABELS
    assert [b.count for b in breakdown] == [2, 1, 0, 1, 0, 1]


def test_outcome_shares_divide_by_all_calls_and_sum_to_one(five_calls) -> None:
    """Each share is count ÷ all calls, so shares add to 100% (FR-014)."""
    breakdown = compute_summary(five_calls, CAMPAIGNS).outcome_breakdown
    assert breakdown[0].share == pytest.approx(0.4)
    assert all(b.denominator == 5 for b in breakdown)
    assert sum(b.share for b in breakdown) == pytest.approx(1.0)


def test_no_raw_outcome_codes_in_labels(five_calls) -> None:
    """Labels never show codes such as not_qualified (FR-020)."""
    labels = [b.label for b in compute_summary(five_calls, CAMPAIGNS).outcome_breakdown]
    assert not any("_" in label for label in labels)


def test_revenue_metrics(five_calls) -> None:
    """Total revenue, revenue per call and average booking value follow FR-015."""
    summary = compute_summary(five_calls, CAMPAIGNS)
    assert summary.total_revenue == pytest.approx(350.0)

    per_call = summary.revenue_per_call
    assert per_call.value == pytest.approx(70.0)
    assert (per_call.numerator, per_call.denominator, per_call.denominator_label) == (
        pytest.approx(350.0), 5, "calls",
    )

    booking = summary.average_booking_value
    assert booking.value == pytest.approx(175.0)
    assert (booking.numerator, booking.denominator, booking.denominator_label) == (
        pytest.approx(350.0), 2, "booked calls",
    )


def test_total_revenue_is_rounded_to_cents() -> None:
    """Floating-point sums are rounded to whole cents."""
    calls = [make_call(f"c_{n}", revenue_usd=0.1) for n in range(3)]
    assert compute_summary(calls, CAMPAIGNS).total_revenue == 0.3


def test_average_duration(five_calls) -> None:
    """Average call length = total seconds ÷ all calls (FR-017)."""
    duration = compute_summary(five_calls, CAMPAIGNS).average_duration_seconds
    assert duration.value == pytest.approx(100.0)
    assert (duration.numerator, duration.denominator, duration.denominator_label) == (
        500, 5, "calls",
    )


def test_calls_by_day_uses_utc_and_fills_empty_days(five_calls) -> None:
    """Calls are grouped by UTC date of started_at; days with no calls show 0 (FR-016)."""
    days = compute_summary(five_calls, CAMPAIGNS).calls_by_day
    assert [(d.date.isoformat(), d.count) for d in days] == [
        ("2026-10-12", 2),
        ("2026-10-13", 1),
        ("2026-10-14", 0),
        ("2026-10-15", 2),
    ]


def test_no_booked_calls_gives_empty_booking_value_with_note() -> None:
    """With zero booked calls, average booking value is empty with a note, not zero (FR-022)."""
    calls = [make_call("c_1", outcome="missed", revenue_usd=None)]
    booking = compute_summary(calls, CAMPAIGNS).average_booking_value
    assert booking.value is None
    assert booking.denominator == 0
    assert booking.note == "No booked calls yet"


def test_no_calls_gives_empty_summary_with_notes() -> None:
    """With no calls, has_data is false and every rate or average is empty with a note."""
    summary = compute_summary([], CAMPAIGNS)
    assert summary.has_data is False
    assert summary.total_calls == 0
    assert summary.total_revenue == 0
    for metric in (summary.answer_rate, summary.booking_rate, summary.revenue_per_call,
                   summary.average_booking_value, summary.average_duration_seconds):
        assert metric.value is None
        assert metric.denominator == 0
        assert metric.note
    assert summary.answer_rate.note == "No calls yet"
    assert summary.booking_rate.note == "No calls yet"
    assert summary.outcome_breakdown == []
    assert summary.calls_by_day == []
    assert summary.calls_by_campaign == []


def test_latest_mode_counts_each_call_once() -> None:
    """In latest mode, an earlier version of a call is not counted."""
    calls = [
        make_call("c_1", updated_at="2026-10-12T00:00:00Z", outcome=None, revenue_usd=None),
        make_call("c_1", updated_at="2026-10-13T00:00:00Z", outcome="booked", revenue_usd=90.0),
    ]
    summary = compute_summary(calls, CAMPAIGNS)
    assert summary.version_mode == "latest"
    assert summary.total_calls == 1
    assert summary.outcome_breakdown[0].count == 1
    assert summary.total_revenue == 90.0
