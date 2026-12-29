"""Spend and non-lead view calculations (spec 2; specs/002-spend-nonlead-view/data-model.md).

All functions are pure: they take call versions, campaigns and locations as Ingestion returns
them (JSON dictionaries) and return results, so they can be tested without any HTTP.

Spend is an estimate: each campaign's daily budget times the days in the period. All values
keep full precision; the UI rounds only when showing them (FR-120a).
"""

from datetime import date
from typing import Any, Iterable, Protocol, TypeVar

from analytics.metrics import _when, latest_versions
from analytics.models import Figure, Period, RowKind, SpendView, VersionMode

EMPTY_MESSAGE = "No calls loaded yet. Upload a calls file to see spend."
LOCATION_CAPTION = ("Location spend is estimated by splitting each campaign's budget by its "
                    "share of calls at each location.")

# Plain-language note shown with "—" for every row kind except paid (data-model.md "Row kinds").
KIND_NOTES: dict[RowKind, str] = {
    RowKind.paid_no_calls: "No calls yet",
    RowKind.no_budget: "No budget",
    RowKind.no_campaign: "No campaign",
    RowKind.unknown_campaign: "Campaign not in the campaigns file",
    RowKind.no_paid_campaigns: "No paid campaigns",
    RowKind.no_campaigns_loaded: "Upload a campaigns file to see spend.",
}
# Kinds whose spend is a known amount (budgeted) or a known $0; the rest have unknown spend.
_BUDGETED_KINDS = {RowKind.paid, RowKind.paid_no_calls}
_ZERO_SPEND_KINDS = {RowKind.no_budget, RowKind.no_paid_campaigns}

Call = dict[str, Any]


class _Labeled(Protocol):
    """Anything with a label and a spend, such as a SpendRow."""

    label: str
    spend: float | None


RowT = TypeVar("RowT", bound=_Labeled)


def compute_period(calls: list[Call]) -> Period | None:
    """Return the period: first to last UTC start date, both days counted (FR-102).

    Args:
        calls: The call versions being counted.

    Returns:
        The period, or None when there are no calls.
    """
    if not calls:
        return None
    dates: list[date] = [_when(call["started_at"]).date() for call in calls]
    start, end = min(dates), max(dates)
    return Period(start=start, end=end, days=(end - start).days + 1)


def campaign_spend(daily_budget: float, days: int) -> float:
    """Return a campaign's estimated spend: daily budget times days (FR-103).

    Args:
        daily_budget: The campaign's daily budget in US dollars.
        days: Days in the period.

    Returns:
        Spend in US dollars, full precision.
    """
    return daily_budget * days


def classify_campaign(daily_budget: float, calls: int) -> RowKind | None:
    """Return the row kind of a loaded campaign (data-model.md "Row kinds").

    Args:
        daily_budget: The campaign's daily budget.
        calls: Its calls in the call set.

    Returns:
        paid, paid_no_calls or no_budget; None for a $0 campaign with no calls (not listed).
    """
    if daily_budget > 0:
        return RowKind.paid if calls else RowKind.paid_no_calls
    return RowKind.no_budget if calls else None


def row_spend(kind: RowKind, amount: float) -> tuple[float | None, str | None]:
    """Return the spend shown for a row and the note shown when it is unknown (FR-107).

    Args:
        kind: The row kind.
        amount: The row's computed spend.

    Returns:
        (spend, note): a number and no note for budgeted kinds, 0.0 for $0 kinds, and
        (None, note) when spend is unknown.
    """
    if kind in _BUDGETED_KINDS:
        return amount, None
    if kind in _ZERO_SPEND_KINDS:
        return 0.0, None
    return None, KIND_NOTES[kind]


def figure(numerator: float, denominator: float, label: str, note: str) -> Figure:
    """Divide with caption parts; empty with a note when there is nothing to divide by (FR-120).

    Args:
        numerator: Top of the calculation.
        denominator: What it is divided by.
        label: Plain name of the denominator, e.g. "leads".
        note: Message shown when the denominator is zero.

    Returns:
        The figure; value is None when the denominator is zero.
    """
    if denominator == 0:
        return Figure(value=None, numerator=numerator, denominator=denominator,
                      denominator_label=label, note=note)
    return Figure(value=numerator / denominator, numerator=numerator, denominator=denominator,
                  denominator_label=label)


def sort_rows(rows: Iterable[RowT]) -> list[RowT]:
    """Order rows by spend, highest first; $0 and unknown spend last; ties by label (FR-118).

    Args:
        rows: Rows with a label and a spend.

    Returns:
        The rows in display order.
    """
    def key(row: RowT) -> tuple[int, float, str]:
        """Sort key: spending rows first by spend descending, then the rest by label."""
        if row.spend is not None and row.spend > 0:
            return (0, -row.spend, row.label)
        return (1, 0.0, row.label)

    return sorted(rows, key=key)


def compute_spend_view(
    calls: list[Call],
    campaigns: list[dict[str, Any]],
    locations: list[dict[str, Any]],
    version_mode: VersionMode = VersionMode.latest,
) -> SpendView:
    """Compute everything the Spend page shows (spec 2).

    Args:
        calls: Every stored call version from Ingestion.
        campaigns: Every stored campaign from Ingestion.
        locations: Every stored location from Ingestion.
        version_mode: "latest" counts one version per call; "all" counts every version.

    Returns:
        The spend view; an empty state when no calls are loaded.
    """
    rows = latest_versions(calls) if version_mode == VersionMode.latest else list(calls)
    period = compute_period(rows)
    if period is None:
        return SpendView(version_mode=version_mode, has_data=False, empty_message=EMPTY_MESSAGE,
                         campaigns=[], channels=[], locations=[], chart=[],
                         location_caption=LOCATION_CAPTION)
    return SpendView(version_mode=version_mode, has_data=True, period=period, campaigns=[],
                     channels=[], locations=[], chart=[], location_caption=LOCATION_CAPTION)
