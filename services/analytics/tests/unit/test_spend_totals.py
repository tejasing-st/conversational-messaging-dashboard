"""Totals line (T015; data-model.md "Tables" Totals; FR-108)."""

import pytest

from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, SPEND_TOTAL, spend_calls


def _totals(campaigns=None):
    """Return the totals for the spend fixtures."""
    view = compute_spend_view(spend_calls(), SPEND_CAMPAIGNS if campaigns is None else campaigns,
                              SPEND_LOCATIONS)
    assert view.totals is not None
    return view.totals


def test_total_spend_includes_budgeted_campaigns_without_calls() -> None:
    """Total spend = paid campaigns plus budgeted campaigns with no calls."""
    assert _totals().spend == SPEND_TOTAL


def test_counts_cover_paid_campaigns_only() -> None:
    """Calls, leads, bookings and revenue count only paid campaigns' calls (FR-108)."""
    totals = _totals()
    assert (totals.calls, totals.leads, totals.bookings, totals.booked_revenue) == (6, 2, 1, 300.0)


def test_cost_numbers_use_total_spend() -> None:
    """Cost numbers divide total spend by the paid sums; return = revenue ÷ total spend."""
    totals = _totals()
    assert totals.cost_per_call.value == pytest.approx(510.0 / 6)
    assert totals.cost_per_lead.value == pytest.approx(510.0 / 2)
    assert totals.cost_per_booking.value == pytest.approx(510.0)
    assert totals.return_on_spend.value == pytest.approx(300.0 / 510.0)
    assert totals.return_on_spend.denominator_label == "spend"


def test_caption() -> None:
    """The totals caption says they cover paid campaigns only."""
    assert _totals().caption == "Totals include paid campaigns only."


def test_no_campaigns_loaded_makes_spend_unknown() -> None:
    """Without a campaigns file, spend is unknown and every cost number says so."""
    totals = _totals(campaigns=[])
    note = "Upload a campaigns file to see spend."
    assert (totals.spend, totals.spend_note) == (None, note)
    for value in (totals.cost_per_call, totals.cost_per_lead, totals.cost_per_booking,
                  totals.return_on_spend):
        assert (value.value, value.note) == (None, note)


def test_only_zero_budget_campaigns_gives_no_paid_campaigns() -> None:
    """When every loaded campaign has a $0 budget, total spend is $0 and costs say so."""
    free = [dict(c, daily_budget_usd=0.0) for c in SPEND_CAMPAIGNS]
    totals = _totals(campaigns=free)
    assert totals.spend == 0.0
    assert (totals.cost_per_call.value, totals.cost_per_call.note) == (None, "No paid campaigns")
