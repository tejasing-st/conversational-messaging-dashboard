"""All-versions mode on the Spend page (T036; FR-119)."""

from analytics.models import VersionMode
from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, SPEND_TOTAL, spend_call, spend_calls


def _with_update():
    """Spend fixtures plus an older version of p2 (not qualified) and of s1 (missed)."""
    return spend_calls() + [
        spend_call("p2", "cmp_paid", "not_qualified", updated="2026-10-11T16:00:00Z"),
        spend_call("s1", "cmp_social", None, updated="2026-10-11T16:00:00Z"),
    ]


def test_latest_counts_one_version_per_call() -> None:
    """Latest mode ignores the older versions."""
    view = compute_spend_view(_with_update(), SPEND_CAMPAIGNS, SPEND_LOCATIONS, VersionMode.latest)
    assert sum(r.calls for r in view.campaigns) == 9
    assert view.totals is not None and view.totals.non_leads == 3


def test_all_versions_counts_every_version() -> None:
    """All mode counts every version in calls, outcomes and shares."""
    view = compute_spend_view(_with_update(), SPEND_CAMPAIGNS, SPEND_LOCATIONS, VersionMode.all)
    assert view.version_mode == VersionMode.all
    paid = next(r for r in view.campaigns if r.label == "Paid Search")
    assert (paid.calls, paid.non_leads) == (5, 2)
    assert view.totals is not None
    assert (view.totals.calls, view.totals.non_leads) == (8, 4)
    share = view.totals.all_calls_non_lead_share
    assert (share.numerator, share.denominator) == (5, 11)


def test_spend_unchanged_between_modes_when_period_is_the_same() -> None:
    """Spend is the same in both modes when the period does not change (FR-119)."""
    latest = compute_spend_view(_with_update(), SPEND_CAMPAIGNS, SPEND_LOCATIONS,
                                VersionMode.latest)
    every = compute_spend_view(_with_update(), SPEND_CAMPAIGNS, SPEND_LOCATIONS, VersionMode.all)
    assert latest.period == every.period
    assert latest.totals is not None and every.totals is not None
    assert latest.totals.spend == every.totals.spend == SPEND_TOTAL
    assert [r.spend for r in latest.campaigns] == [r.spend for r in every.campaigns]


def test_period_uses_all_versions_start_dates() -> None:
    """In all mode, an older version's earlier start date widens the period."""
    calls = spend_calls() + [spend_call("p2", "cmp_paid", "missed", day=8,
                                        updated="2026-10-08T16:00:00Z")]
    every = compute_spend_view(calls, SPEND_CAMPAIGNS, SPEND_LOCATIONS, VersionMode.all)
    latest = compute_spend_view(calls, SPEND_CAMPAIGNS, SPEND_LOCATIONS, VersionMode.latest)
    assert every.period is not None and latest.period is not None
    assert (every.period.days, latest.period.days) == (5, 3)
