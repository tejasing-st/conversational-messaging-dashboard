"""Period and campaign spend rules (T003; data-model.md "Derived values"; FR-102, FR-103)."""

from datetime import date

from analytics.spend import campaign_spend, compute_period
from conftest import spend_call, spend_calls


def test_period_spans_first_to_last_start_date_both_counted() -> None:
    """Calls on Oct 10 and Oct 12 give a 3-day period."""
    period = compute_period(spend_calls())
    assert period is not None
    assert (period.start, period.end, period.days) == (date(2026, 10, 10), date(2026, 10, 12), 3)


def test_single_day_period_is_one_day() -> None:
    """All calls on one day give a 1-day period."""
    period = compute_period([spend_call("a", "cmp_paid", "booked", day=5)])
    assert period is not None
    assert period.days == 1


def test_period_uses_utc_date_of_started_at() -> None:
    """A start time with an offset is converted to its UTC date before counting days."""
    late = spend_call("a", "cmp_paid", "booked")
    late["started_at"] = "2026-10-11T20:30:00-05:00"  # 01:30 UTC on Oct 12
    early = spend_call("b", "cmp_paid", "booked", day=11)
    period = compute_period([late, early])
    assert period is not None
    assert (period.start, period.end, period.days) == (date(2026, 10, 11), date(2026, 10, 12), 2)


def test_no_calls_has_no_period() -> None:
    """Without calls there is no period."""
    assert compute_period([]) is None


def test_campaign_spend_is_budget_times_days() -> None:
    """Spend is the daily budget times the days in the period (FR-103)."""
    assert campaign_spend(150.0, 60) == 9000.0
    assert campaign_spend(0.0, 60) == 0.0
    assert campaign_spend(33.33, 3) == 33.33 * 3
