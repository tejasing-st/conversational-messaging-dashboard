"""Confidence badges on the Spend page (spec 3 T057; FR-225).

Every non-null figure carries a confidence based on its row's calls; dashed figures carry none.
The totals line uses the paid campaigns' calls; the all-calls non-lead share uses every call.
"""

from analytics.confidence import confidence
from analytics.models import Figure
from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, spend_call, spend_calls


def _figures(row) -> dict[str, Figure]:
    """Return every Figure field of a row or totals line by name."""
    return {name: value for name, value in row if isinstance(value, Figure)}


def _calls() -> list[dict]:
    """The spend fixtures plus one Paid Search call with an empty outcome."""
    return spend_calls() + [spend_call("p5", "cmp_paid", None)]


def _view():
    """The spend view for the fixtures."""
    return compute_spend_view(_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)


def test_row_figures_use_the_rows_calls() -> None:
    """Paid Search has 5 calls, 1 with an empty outcome; all its figures share that badge."""
    view = _view()
    paid = next(row for row in view.campaigns if row.label == "Paid Search")
    expected = confidence(5, 1)
    figures = _figures(paid)
    assert figures
    for name, fig in figures.items():
        if fig.value is not None:
            assert fig.confidence == expected, name


def test_dashed_figures_have_no_confidence() -> None:
    """Rows whose figures are dashes (no spend, no calls) carry no badge on them."""
    view = _view()
    for row in view.campaigns + view.channels + view.locations:
        for name, fig in _figures(row).items():
            if fig.value is None:
                assert fig.confidence is None, (row.label, name)
            else:
                assert fig.confidence is not None, (row.label, name)


def test_every_table_row_gets_its_own_calls() -> None:
    """Channel and location rows use their own call counts."""
    view = _view()
    for row in view.channels + view.locations:
        share = row.non_lead_share
        if share.value is not None:
            assert share.confidence.calls == row.calls


def test_totals_use_paid_calls_and_all_calls() -> None:
    """Totals figures use paid campaign calls; the all-calls share uses every call."""
    view = _view()
    paid_calls = sum(row.calls for row in view.campaigns if row.kind.value == "paid")
    totals = view.totals
    assert totals.cost_per_call.confidence == confidence(paid_calls, 1)
    assert totals.non_lead_share.confidence == confidence(paid_calls, 1)
    assert totals.all_calls_non_lead_share.confidence == confidence(len(_calls()), 1)


def test_values_are_unchanged() -> None:
    """Badges sit beside the values; spec 2 numbers do not move."""
    view = compute_spend_view(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    paid = next(row for row in view.campaigns if row.label == "Paid Search")
    assert paid.spend == 300.0
    assert paid.cost_per_call.value == 300.0 / 4
    assert paid.cost_per_lead.value == 300.0 / 2
    assert paid.return_on_spend.value == 300.0 / 300.0
