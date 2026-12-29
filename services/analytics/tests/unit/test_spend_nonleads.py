"""Non-lead share, spend on non-leads, all-calls share and the tag (T022; data-model.md
"Derived values"; FR-109 to FR-113)."""

import pytest

from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, spend_call, spend_calls


@pytest.fixture()
def view():
    """The spend view for the spend fixtures (9 calls, 4 not qualified)."""
    return compute_spend_view(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)


def _row(view, label):
    """Return one campaign row by label."""
    return next(r for r in view.campaigns if r.label == label)


def test_non_lead_share_counts_only_not_qualified_over_all_calls(view) -> None:
    """Missed, voicemail and unknown outcomes are in the denominator only (FR-109, FR-110)."""
    paid = _row(view, "Paid Search")  # booked, qualified, not qualified, missed
    assert paid.non_leads == 1
    assert (paid.non_lead_share.value, paid.non_lead_share.numerator,
            paid.non_lead_share.denominator, paid.non_lead_share.denominator_label) == (
        0.25, 1, 4, "calls")
    unknown = _row(view, "Unknown campaign")  # voicemail only
    assert unknown.non_lead_share.value == 0.0


def test_spend_on_non_leads_is_spend_times_share(view) -> None:
    """Spend on non-leads = spend × non-lead share (FR-111)."""
    assert _row(view, "Paid Search").spend_on_non_leads.value == pytest.approx(75.0)
    assert _row(view, "Social Ads").spend_on_non_leads.value == pytest.approx(150.0)
    assert _row(view, "Paid Search").spend_on_non_leads.numerator == 300.0


@pytest.mark.parametrize(
    ("label", "note"),
    [("Organic Site", "No budget"), ("No campaign", "No campaign"),
     ("Unknown campaign", "Campaign not in the campaigns file"), ("Idle Display", "No calls yet")],
)
def test_rows_without_spend_show_share_but_dash_for_non_lead_spend(view, label, note) -> None:
    """No-spend rows still show non-lead share; spend on non-leads is a dash (FR-111)."""
    row = _row(view, label)
    assert (row.spend_on_non_leads.value, row.spend_on_non_leads.note) == (None, note)
    if row.calls:
        assert row.non_lead_share.value is not None


def test_totals_non_lead_numbers(view) -> None:
    """Totals: paid non-lead share, sum of spend on non-leads, all-calls share (FR-110-112)."""
    totals = view.totals
    assert totals is not None
    assert totals.non_leads == 3
    assert totals.non_lead_share.value == pytest.approx(3 / 6)
    assert totals.spend_on_non_leads.value == pytest.approx(225.0)
    share = totals.all_calls_non_lead_share
    assert (share.value, share.numerator, share.denominator, share.denominator_label) == (
        pytest.approx(4 / 9), 4, 9, "calls")


def test_tag_rows_strictly_above_all_calls_share(view) -> None:
    """Rows above the all-calls share (4/9) are tagged; equal or below are not (FR-112a)."""
    tagged = {r.label for r in view.campaigns if r.above_average_non_leads}
    assert tagged == {"Social Ads", "No campaign"}


def test_row_equal_to_average_is_not_tagged() -> None:
    """A row exactly at the all-calls share gets no tag."""
    calls = [spend_call("a", "cmp_paid", "not_qualified"), spend_call("b", "cmp_paid", "booked"),
             spend_call("c", "cmp_social", "not_qualified"),
             spend_call("d", "cmp_social", "booked")]
    view = compute_spend_view(calls, SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    assert not any(r.above_average_non_leads for r in view.campaigns)


def test_rows_without_calls_are_never_tagged(view) -> None:
    """A row with 0 calls gets no tag."""
    assert _row(view, "Idle Display").above_average_non_leads is False


def test_no_call_dropped_for_its_outcome(view) -> None:
    """Every call is counted in some campaign row, whatever its outcome (FR-113)."""
    assert sum(r.calls for r in view.campaigns) == 9
    assert sum(r.non_leads for r in view.campaigns) == 4
