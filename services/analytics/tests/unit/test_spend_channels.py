"""Channel table rows (T029; data-model.md "Tables" Channel rows, "Row kinds"; FR-114, FR-117)."""

import pytest

from analytics.models import RowKind
from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, SPEND_TOTAL, spend_call, spend_calls


def _channels(calls=None, campaigns=None):
    """Return channel rows keyed by label for the spend fixtures."""
    view = compute_spend_view(spend_calls() if calls is None else calls,
                              SPEND_CAMPAIGNS if campaigns is None else campaigns,
                              SPEND_LOCATIONS)
    return view.channels


def _by_label(rows):
    """Index rows by label."""
    return {row.label: row for row in rows}


def test_rows_order_and_display_names() -> None:
    """One row per channel with calls or campaign spend, display names, spend order."""
    assert [r.label for r in _channels()] == ["Paid search", "Social", "Display", "Organic"]


def test_calls_grouped_by_the_calls_own_channel() -> None:
    """No-campaign and unknown-campaign calls count under their own channel (FR-114)."""
    rows = _by_label(_channels())
    assert rows["Paid search"].calls == 5  # 4 paid campaign calls + 1 unknown campaign
    assert rows["Organic"].calls == 2  # $0 campaign call + no-campaign call
    assert sum(r.calls for r in rows.values()) == 9


def test_spend_is_sum_of_matching_campaigns_and_costs_use_all_calls() -> None:
    """Channel spend = campaigns with that channel; costs divide by all channel calls."""
    rows = _by_label(_channels())
    assert rows["Paid search"].spend == 300.0
    assert rows["Paid search"].cost_per_call.value == pytest.approx(60.0)
    assert sum(r.spend or 0 for r in rows.values()) == SPEND_TOTAL


def test_call_channel_differs_from_campaign_channel() -> None:
    """A call counts under its own channel; its campaign's spend stays with the campaign's."""
    calls = [spend_call("a", "cmp_paid", "booked", channel="referral", revenue=50.0)]
    rows = _by_label(_channels(calls=calls))
    assert rows["Referral"].calls == 1
    assert rows["Referral"].spend == 0.0
    assert rows["Paid search"].calls == 0
    assert rows["Paid search"].spend == 100.0  # 1-day period


def test_budgeted_channel_without_calls() -> None:
    """A channel with campaign spend but no calls keeps its spend; costs say "No calls yet"."""
    row = _by_label(_channels())["Display"]
    assert (row.kind, row.spend, row.calls) == (RowKind.paid, 60.0, 0)
    assert (row.cost_per_call.value, row.cost_per_call.note) == (None, "No calls yet")


def test_zero_spend_channel_says_no_paid_campaigns() -> None:
    """A $0 channel shows dashes with "No paid campaigns" but keeps its non-lead share."""
    row = _by_label(_channels())["Organic"]
    assert (row.kind, row.spend) == (RowKind.no_paid_campaigns, 0.0)
    for value in (row.cost_per_call, row.cost_per_lead, row.cost_per_booking,
                  row.return_on_spend, row.spend_on_non_leads):
        assert (value.value, value.note) == (None, "No paid campaigns")
    assert row.non_lead_share.value == 0.5


def test_tag_uses_all_calls_share() -> None:
    """Channel rows are tagged against the all-calls non-lead share (4 of 9)."""
    tagged = {r.label for r in _channels() if r.above_average_non_leads}
    assert tagged == {"Social", "Organic"}


def test_no_campaigns_loaded() -> None:
    """Without a campaigns file every channel row has unknown spend with the upload note."""
    rows = _channels(campaigns=[])
    assert rows
    for row in rows:
        assert (row.kind, row.spend, row.spend_note) == (
            RowKind.no_campaigns_loaded, None, "Upload a campaigns file to see spend.")
        assert row.cost_per_call.note == "Upload a campaigns file to see spend."
