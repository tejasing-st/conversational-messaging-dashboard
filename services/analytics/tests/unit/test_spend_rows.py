"""Row kinds, their spend and notes, and row ordering (T004; data-model.md "Row kinds",
"Ordering"; FR-107, FR-118)."""

from types import SimpleNamespace

import pytest

from analytics.models import RowKind
from analytics.spend import KIND_NOTES, classify_campaign, figure, row_spend, sort_rows


@pytest.mark.parametrize(
    ("budget", "calls", "kind"),
    [
        (100.0, 3, RowKind.paid),
        (100.0, 0, RowKind.paid_no_calls),
        (0.0, 3, RowKind.no_budget),
        (0.0, 0, None),
    ],
)
def test_classify_campaign(budget: float, calls: int, kind: RowKind | None) -> None:
    """Loaded campaigns are paid, paid without calls, no budget, or not listed."""
    assert classify_campaign(budget, calls) == kind


def test_kind_notes_are_plain_language() -> None:
    """Every row kind except paid has its plain-language note."""
    assert KIND_NOTES == {
        RowKind.paid_no_calls: "No calls yet",
        RowKind.no_budget: "No budget",
        RowKind.no_campaign: "No campaign",
        RowKind.unknown_campaign: "Campaign not in the campaigns file",
        RowKind.no_paid_campaigns: "No paid campaigns",
        RowKind.no_campaigns_loaded: "Upload a campaigns file to see spend.",
    }


@pytest.mark.parametrize(
    ("kind", "amount", "expected"),
    [
        (RowKind.paid, 300.0, (300.0, None)),
        (RowKind.paid_no_calls, 60.0, (60.0, None)),
        (RowKind.no_budget, 0.0, (0.0, None)),
        (RowKind.no_paid_campaigns, 0.0, (0.0, None)),
        (RowKind.no_campaign, 0.0, (None, "No campaign")),
        (RowKind.unknown_campaign, 0.0, (None, "Campaign not in the campaigns file")),
        (RowKind.no_campaigns_loaded, 0.0, (None, "Upload a campaigns file to see spend.")),
    ],
)
def test_row_spend(kind: RowKind, amount: float, expected: tuple) -> None:
    """Spend is a number for budgeted kinds, 0 for $0 kinds, and unknown (with note) otherwise."""
    assert row_spend(kind, amount) == expected


def test_figure_divides_and_keeps_caption_parts() -> None:
    """A figure carries value, numerator, denominator and its label (FR-120)."""
    result = figure(9000.0, 214, "leads", "No leads yet")
    assert result.value == pytest.approx(9000.0 / 214)
    assert (result.numerator, result.denominator, result.denominator_label, result.note) == (
        9000.0, 214, "leads", None)


def test_figure_with_zero_denominator_is_empty_with_note() -> None:
    """Dividing by zero gives no value and the note, never 0 or infinity (FR-120)."""
    result = figure(9000.0, 0, "leads", "No leads yet")
    assert result.value is None
    assert result.note == "No leads yet"
    assert result.denominator == 0


def test_sort_rows_by_spend_then_zero_and_unknown_last() -> None:
    """Spend high to low, ties by name; $0 and unknown spend after, by name (FR-118)."""
    rows = [
        SimpleNamespace(label="Zeta", spend=0.0),
        SimpleNamespace(label="Beta", spend=500.0),
        SimpleNamespace(label="No campaign", spend=None),
        SimpleNamespace(label="Alpha", spend=500.0),
        SimpleNamespace(label="Gamma", spend=900.0),
        SimpleNamespace(label="Apex", spend=0.0),
    ]
    assert [r.label for r in sort_rows(rows)] == [
        "Gamma", "Alpha", "Beta", "Apex", "No campaign", "Zeta"]
