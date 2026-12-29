"""Campaign table rows (T014; data-model.md "Tables" Campaign rows, "Row kinds",
"Derived values"; FR-104, FR-104a, FR-105, FR-106, FR-107, FR-118)."""

import pytest

from analytics.models import RowKind
from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, spend_call, spend_calls


def _rows(calls=None, campaigns=None):
    """Return campaign rows keyed by label for the spend fixtures."""
    view = compute_spend_view(spend_calls() if calls is None else calls,
                              SPEND_CAMPAIGNS if campaigns is None else campaigns,
                              SPEND_LOCATIONS)
    return view.campaigns


def _by_label(rows):
    """Index rows by label."""
    return {row.label: row for row in rows}


def test_rows_and_order() -> None:
    """Paid rows by spend first, then $0 / unknown rows by label (FR-104, FR-104a, FR-118)."""
    assert [r.label for r in _rows()] == [
        "Paid Search", "Social Ads", "Idle Display",
        "No campaign", "Organic Site", "Unknown campaign",
    ]


def test_kinds() -> None:
    """Each row carries its kind (data-model.md "Row kinds")."""
    kinds = {r.label: r.kind for r in _rows()}
    assert kinds == {
        "Paid Search": RowKind.paid, "Social Ads": RowKind.paid,
        "Idle Display": RowKind.paid_no_calls, "Organic Site": RowKind.no_budget,
        "No campaign": RowKind.no_campaign, "Unknown campaign": RowKind.unknown_campaign,
    }


def test_paid_row_counts_and_costs() -> None:
    """Spend, counts, cost per call/lead/booking and return on spend (FR-105, FR-106)."""
    row = _by_label(_rows())["Paid Search"]
    assert row.spend == 300.0
    assert (row.calls, row.leads, row.bookings, row.booked_revenue) == (4, 2, 1, 300.0)
    assert row.cost_per_call.value == 75.0
    assert (row.cost_per_call.numerator, row.cost_per_call.denominator,
            row.cost_per_call.denominator_label) == (300.0, 4, "calls")
    assert row.cost_per_lead.value == 150.0
    assert row.cost_per_lead.denominator_label == "leads"
    assert row.cost_per_booking.value == 300.0
    assert row.cost_per_booking.denominator_label == "bookings"
    assert row.return_on_spend.value == 1.0
    assert (row.return_on_spend.numerator, row.return_on_spend.denominator,
            row.return_on_spend.denominator_label) == (300.0, 300.0, "spend")


def test_paid_row_without_leads_or_bookings_shows_notes() -> None:
    """Zero leads or bookings give a dash with a note, never 0 or infinity (FR-120)."""
    row = _by_label(_rows())["Social Ads"]
    assert row.cost_per_lead.value is None
    assert row.cost_per_lead.note == "No leads yet"
    assert row.cost_per_booking.value is None
    assert row.cost_per_booking.note == "No bookings yet"
    assert row.cost_per_call.value == 75.0


def test_zero_revenue_gives_zero_return() -> None:
    """Spend with no booked revenue returns $0.00 per $1 (spec edge case)."""
    row = _by_label(_rows())["Social Ads"]
    assert row.return_on_spend.value == 0.0


def test_budgeted_campaign_without_calls() -> None:
    """A budgeted campaign with no calls keeps its spend; cost numbers say "No calls yet"."""
    row = _by_label(_rows())["Idle Display"]
    assert row.spend == 60.0
    assert row.calls == 0
    for value in (row.cost_per_call, row.cost_per_lead, row.cost_per_booking,
                  row.return_on_spend):
        assert value.value is None
        assert value.note == "No calls yet"


@pytest.mark.parametrize(
    ("label", "spend", "spend_note", "note", "calls"),
    [
        ("Organic Site", 0.0, None, "No budget", 1),
        ("No campaign", None, "No campaign", "No campaign", 1),
        ("Unknown campaign", None, "Campaign not in the campaigns file",
         "Campaign not in the campaigns file", 1),
    ],
)
def test_rows_without_spend(label, spend, spend_note, note, calls) -> None:
    """$0, no-campaign and unknown-campaign rows show dashes with their note (FR-107)."""
    row = _by_label(_rows())[label]
    assert (row.spend, row.spend_note, row.calls) == (spend, spend_note, calls)
    for value in (row.cost_per_call, row.cost_per_lead, row.cost_per_booking,
                  row.return_on_spend):
        assert (value.value, value.note) == (None, note)


def test_zero_budget_campaign_without_calls_is_left_out() -> None:
    """A $0 campaign with no calls has neither calls nor spend, so it is not listed."""
    campaigns = SPEND_CAMPAIGNS + [{"campaign_id": "cmp_none", "name": "Never Used",
                                    "channel": "direct", "daily_budget_usd": 0.0}]
    assert "Never Used" not in _by_label(_rows(campaigns=campaigns))


def test_unknown_campaign_ids_share_one_row() -> None:
    """Different unknown IDs form a single "Unknown campaign" row."""
    calls = [spend_call("a", "cmp_x", "booked", revenue=10.0),
             spend_call("b", "cmp_y", "missed")]
    rows = _rows(calls=calls)
    unknown = [r for r in rows if r.kind == RowKind.unknown_campaign]
    assert len(unknown) == 1
    assert unknown[0].calls == 2


def test_no_campaigns_loaded_puts_every_campaign_call_in_unknown_row() -> None:
    """With no campaigns file, calls with an ID are all in the Unknown campaign row."""
    rows = _by_label(_rows(campaigns=[]))
    assert set(rows) == {"Unknown campaign", "No campaign"}
    assert rows["Unknown campaign"].calls == 8
