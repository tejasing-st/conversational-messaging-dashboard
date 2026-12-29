"""Location table rows and the spend split (T030; data-model.md "Tables" Location rows,
"Row kinds", "Invariants"; FR-115, FR-116, FR-117, SC-103)."""

import pytest

from analytics.models import RowKind
from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, SPEND_TOTAL, spend_call, spend_calls


def _view(calls=None, campaigns=None):
    """Return the spend view for the spend fixtures."""
    return compute_spend_view(spend_calls() if calls is None else calls,
                              SPEND_CAMPAIGNS if campaigns is None else campaigns,
                              SPEND_LOCATIONS)


def _by_label(rows):
    """Index rows by label."""
    return {row.label: row for row in rows}


def test_rows_and_spend_split() -> None:
    """Each paid campaign's spend is split by its share of calls per location (FR-115)."""
    rows = _view().locations
    assert [r.label for r in rows] == ["Austin", "Boise", "Not linked to a location"]
    spend = {r.label: r.spend for r in rows}
    # Paid Search $300 split 2/2 between Austin and Boise; Social Ads $150 all in Austin.
    assert spend == {"Austin": pytest.approx(300.0), "Boise": pytest.approx(150.0),
                     "Not linked to a location": 60.0}


def test_forty_sixty_split() -> None:
    """$9,000 with 40% / 60% of calls gives $3,600 / $5,400."""
    campaign = [{"campaign_id": "c", "name": "C", "channel": "social",
                 "daily_budget_usd": 9000.0}]
    calls = ([spend_call(f"a{i}", "c", "booked", location_id="loc_a") for i in range(2)]
             + [spend_call(f"b{i}", "c", "booked", location_id="loc_b") for i in range(3)])
    spend = {r.label: r.spend for r in _view(calls=calls, campaigns=campaign).locations}
    assert spend == {"Boise": pytest.approx(5400.0), "Austin": pytest.approx(3600.0)}


def test_calls_without_paid_campaign_add_calls_not_spend() -> None:
    """No-campaign, unknown-campaign and $0 calls count as calls but carry no spend."""
    boise = _by_label(_view().locations)["Boise"]
    assert boise.calls == 4  # 2 Paid Search, 1 Organic Site ($0), 1 no campaign
    assert boise.cost_per_call.value == pytest.approx(150.0 / 4)


def test_unknown_location_row() -> None:
    """Calls at a location not in the locations file form an "Unknown location" row."""
    calls = spend_calls() + [spend_call("z1", "cmp_paid", "booked", location_id="loc_zz",
                                        revenue=10.0)]
    rows = _by_label(_view(calls=calls).locations)
    assert rows["Unknown location"].calls == 1
    assert rows["Unknown location"].spend == pytest.approx(300.0 / 5)


def test_not_linked_row_for_budgeted_campaign_without_calls() -> None:
    """A budgeted campaign with no calls puts its spend in "Not linked to a location"."""
    row = _by_label(_view().locations)["Not linked to a location"]
    assert (row.kind, row.calls, row.spend) == (RowKind.paid_no_calls, 0, 60.0)
    assert row.cost_per_call.note == "No calls yet"


def test_location_without_paid_calls_says_no_paid_campaigns() -> None:
    """A location whose calls all lack a paid campaign shows "No paid campaigns"."""
    calls = [spend_call("n", None, "not_qualified", location_id="loc_a", channel="organic")]
    row = _by_label(_view(calls=calls).locations)["Austin"]
    assert (row.kind, row.spend) == (RowKind.no_paid_campaigns, 0.0)
    assert row.cost_per_call.note == "No paid campaigns"


def test_invariants() -> None:
    """Calls sum to total calls; spend sums to total spend within a cent (SC-103)."""
    view = _view()
    assert sum(r.calls for r in view.locations) == 9
    assert sum(r.spend or 0 for r in view.locations) == pytest.approx(SPEND_TOTAL, abs=0.01)
    assert sum(r.non_leads for r in view.locations) == 4


def test_tag_and_no_campaigns_loaded() -> None:
    """Tags use the all-calls share; with no campaigns loaded every row has unknown spend."""
    assert {r.label for r in _view().locations if r.above_average_non_leads} == {"Boise"}
    for row in _view(campaigns=[]).locations:
        assert (row.kind, row.spend) == (RowKind.no_campaigns_loaded, None)
