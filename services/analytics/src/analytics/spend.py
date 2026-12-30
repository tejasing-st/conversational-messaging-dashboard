"""Spend and non-lead view calculations (spec 2; specs/002-spend-nonlead-view/data-model.md).

All functions are pure: they take call versions, campaigns and locations as Ingestion returns
them (JSON dictionaries) and return results, so they can be tested without any HTTP.

Spend is an estimate: each campaign's daily budget times the days in the period. All values
keep full precision; the UI rounds only when showing them (FR-120a).
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any, Iterable, Protocol, TypeVar

from pydantic import BaseModel

from analytics.confidence import confidence
from analytics.history import CHANNEL_LABELS, UNKNOWN_LOCATION
from analytics.local_time import Zones, local_date, zones_by_location
from analytics.metrics import NO_CAMPAIGN, UNKNOWN_CAMPAIGN, _when, latest_versions
from analytics.models import (
    ChartBar,
    Figure,
    Period,
    RowKind,
    SpendRow,
    SpendTotals,
    SpendView,
    VersionMode,
)

NOT_LINKED_LOCATION = "Not linked to a location"
TOTALS_CAPTION = "Totals include paid campaigns only."
NO_CALLS_NOTE = "No calls yet"
NO_LEADS_NOTE = "No leads yet"
NO_BOOKINGS_NOTE = "No bookings yet"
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
ModelT = TypeVar("ModelT", bound=BaseModel)


def compute_period(calls: list[Call], zones: Zones | None = None) -> Period | None:
    """Return the period: first to last local start date, both days counted (FR-102).

    Args:
        calls: The call versions being counted.
        zones: Location ID to timezone; None (or an unknown zone) counts UTC dates.

    Returns:
        The period, or None when there are no calls.
    """
    if not calls:
        return None
    dates: list[date] = [local_date(call, zones) for call in calls]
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


@dataclass
class _Tally:
    """Running counts for one table row (data-model.md "Derived values")."""

    calls: int = 0
    leads: int = 0
    bookings: int = 0
    booked_revenue: float = 0.0
    non_leads: int = 0
    missing: int = 0

    def add(self, call: Call) -> None:
        """Count one call.

        Args:
            call: The call version.
        """
        outcome = call.get("outcome")
        self.calls += 1
        if outcome in ("booked", "qualified_lead"):
            self.leads += 1
        if outcome == "booked":
            self.bookings += 1
            self.booked_revenue += call.get("revenue_usd") or 0.0
        if outcome == "not_qualified":
            self.non_leads += 1
        if not outcome:
            self.missing += 1


def _tally(calls: Iterable[Call]) -> _Tally:
    """Count a group of calls.

    Args:
        calls: The calls in the group.

    Returns:
        Their tally.
    """
    tally = _Tally()
    for call in calls:
        tally.add(call)
    return tally


def _dash(note: str) -> Figure:
    """Return an empty figure shown as "—" with a note.

    Args:
        note: Plain reason for the dash.

    Returns:
        The figure.
    """
    return Figure(value=None, note=note)


def _with_confidence(model: ModelT, calls: int, missing: int) -> ModelT:
    """Attach a confidence badge to every non-null figure that has none yet (spec 3 FR-225).

    Values are left untouched; dashed figures keep no badge.

    Args:
        model: A table row, the totals line, or a single figure.
        calls: Calls behind the row.
        missing: How many of those calls have an empty outcome.

    Returns:
        The same model, with badges filled in.
    """
    badge = confidence(calls, missing)
    figures = [model] if isinstance(model, Figure) else [value for _, value in model]
    for value in figures:
        if isinstance(value, Figure) and value.value is not None and value.confidence is None:
            value.confidence = badge
    return model


def _costs(spend: float, tally: _Tally) -> dict[str, Figure]:
    """Cost per call, lead and booking and return on spend for a row with spend (FR-105).

    Args:
        spend: The row's spend, above zero.
        tally: The row's counts.

    Returns:
        The four figures keyed by SpendRow field name.
    """
    no_calls = tally.calls == 0
    return {
        "cost_per_call": figure(spend, tally.calls, "calls", NO_CALLS_NOTE),
        "cost_per_lead": figure(spend, tally.leads, "leads",
                                NO_CALLS_NOTE if no_calls else NO_LEADS_NOTE),
        "cost_per_booking": figure(spend, tally.bookings, "bookings",
                                   NO_CALLS_NOTE if no_calls else NO_BOOKINGS_NOTE),
        "return_on_spend": (_dash(NO_CALLS_NOTE) if no_calls
                            else figure(tally.booked_revenue, spend, "spend", NO_CALLS_NOTE)),
    }


def build_row(label: str, kind: RowKind, amount: float, tally: _Tally,
              all_share: float) -> SpendRow:
    """Build one table row, applying the dash rules of its kind (FR-105 to FR-112a).

    Args:
        label: Row label (campaign, channel or location name).
        kind: The row kind.
        amount: The row's computed spend (ignored when the kind has unknown spend).
        tally: The row's counts.
        all_share: Non-lead share across all calls, for the above-average tag.

    Returns:
        The row.
    """
    spend, spend_note = row_spend(kind, amount)
    if kind in (RowKind.paid, RowKind.paid_no_calls) and spend:
        costs = _costs(spend, tally)
    else:
        note = KIND_NOTES[kind] if kind != RowKind.paid else NO_CALLS_NOTE
        costs = {name: _dash(note) for name in
                 ("cost_per_call", "cost_per_lead", "cost_per_booking", "return_on_spend")}
    share = figure(tally.non_leads, tally.calls, "calls", NO_CALLS_NOTE)
    if spend and share.value is not None:
        non_lead_spend = Figure(value=spend * share.value, numerator=spend)
    else:
        non_lead_spend = _dash(KIND_NOTES.get(kind, NO_CALLS_NOTE))
    return _with_confidence(SpendRow(
        label=label,
        kind=kind,
        spend=spend,
        spend_note=spend_note,
        calls=tally.calls,
        leads=tally.leads,
        bookings=tally.bookings,
        booked_revenue=tally.booked_revenue,
        non_leads=tally.non_leads,
        non_lead_share=share,
        spend_on_non_leads=non_lead_spend,
        above_average_non_leads=share.value is not None and share.value > all_share,
        **costs,
    ), tally.calls, tally.missing)


def _campaign_rows(rows: list[Call], campaigns: list[dict[str, Any]],
                   days: int, all_share: float) -> list[SpendRow]:
    """Build the campaign table (data-model.md "Tables" Campaign rows; FR-104, FR-104a).

    Args:
        rows: The call set.
        campaigns: Loaded campaigns.
        days: Days in the period.
        all_share: Non-lead share across all calls, for the tag.

    Returns:
        Campaign rows in display order (FR-118).
    """
    by_id = {c["campaign_id"]: c for c in campaigns}
    groups: dict[str, list[Call]] = {}
    no_campaign: list[Call] = []
    unknown: list[Call] = []
    for call in rows:
        campaign_id = call.get("campaign_id")
        if not campaign_id:
            no_campaign.append(call)
        elif campaign_id in by_id:
            groups.setdefault(campaign_id, []).append(call)
        else:
            unknown.append(call)

    table: list[SpendRow] = []
    for campaign_id, campaign in by_id.items():
        calls = groups.get(campaign_id, [])
        budget = float(campaign["daily_budget_usd"])
        kind = classify_campaign(budget, len(calls))
        if kind is not None:
            table.append(build_row(campaign["name"], kind, campaign_spend(budget, days),
                                   _tally(calls), all_share))
    if no_campaign:
        table.append(build_row(NO_CAMPAIGN, RowKind.no_campaign, 0.0, _tally(no_campaign), all_share))
    if unknown:
        table.append(build_row(UNKNOWN_CAMPAIGN, RowKind.unknown_campaign, 0.0, _tally(unknown), all_share))
    return sort_rows(table)


def _totals(campaign_rows: list[SpendRow], campaigns_loaded: bool,
            all_share: Figure) -> SpendTotals:
    """Build the totals line: paid campaigns only (data-model.md "Tables" Totals; FR-108-112).

    Args:
        campaign_rows: The campaign table.
        campaigns_loaded: False when no campaigns file has been loaded.
        all_share: Non-lead share across all calls (FR-112).

    Returns:
        The totals.
    """
    paid = [r for r in campaign_rows if r.kind == RowKind.paid]
    tally = _Tally(
        calls=sum(r.calls for r in paid),
        leads=sum(r.leads for r in paid),
        bookings=sum(r.bookings for r in paid),
        booked_revenue=sum(r.booked_revenue for r in paid),
        non_leads=sum(r.non_leads for r in paid),
        missing=sum(r.non_lead_share.confidence.missing_outcome for r in paid
                    if r.non_lead_share.confidence is not None),
    )
    spend: float | None = sum(r.spend or 0.0 for r in campaign_rows
                              if r.kind in (RowKind.paid, RowKind.paid_no_calls))
    spend_note: str | None = None
    if not campaigns_loaded:
        spend, spend_note = None, KIND_NOTES[RowKind.no_campaigns_loaded]
        costs = {name: _dash(spend_note) for name in
                 ("cost_per_call", "cost_per_lead", "cost_per_booking", "return_on_spend")}
    elif not spend:
        costs = {name: _dash(KIND_NOTES[RowKind.no_paid_campaigns]) for name in
                 ("cost_per_call", "cost_per_lead", "cost_per_booking", "return_on_spend")}
    else:
        costs = _costs(spend, tally)
    if spend:
        non_lead_spend = Figure(value=sum(r.spend_on_non_leads.value or 0.0 for r in paid),
                                numerator=spend)
    else:
        non_lead_spend = _dash(spend_note or KIND_NOTES[RowKind.no_paid_campaigns])
    return _with_confidence(SpendTotals(
        spend=spend,
        spend_note=spend_note,
        calls=tally.calls,
        leads=tally.leads,
        bookings=tally.bookings,
        booked_revenue=tally.booked_revenue,
        non_leads=tally.non_leads,
        non_lead_share=figure(tally.non_leads, tally.calls, "calls", NO_CALLS_NOTE),
        spend_on_non_leads=non_lead_spend,
        all_calls_non_lead_share=all_share,
        caption=TOTALS_CAPTION,
        **costs,
    ), tally.calls, tally.missing)


def _area_kind(spend: float, campaigns_loaded: bool) -> RowKind:
    """Row kind of a channel or location row (data-model.md "Row kinds"; FR-117).

    Args:
        spend: The row's spend.
        campaigns_loaded: False when no campaigns file has been loaded.

    Returns:
        no_campaigns_loaded, paid (spend above zero) or no_paid_campaigns.
    """
    if not campaigns_loaded:
        return RowKind.no_campaigns_loaded
    return RowKind.paid if spend > 0 else RowKind.no_paid_campaigns


def _channel_rows(rows: list[Call], campaigns: list[dict[str, Any]], days: int,
                  all_share: float) -> list[SpendRow]:
    """Build the channel table (data-model.md "Tables" Channel rows; FR-114, FR-117).

    Calls count under their own marketing channel; a channel's spend is the spend of the
    loaded campaigns with that channel.

    Args:
        rows: The call set.
        campaigns: Loaded campaigns.
        days: Days in the period.
        all_share: Non-lead share across all calls, for the tag.

    Returns:
        Channel rows in display order (FR-118).
    """
    calls_by_channel: dict[str, list[Call]] = defaultdict(list)
    for call in rows:
        calls_by_channel[call["marketing_channel"]].append(call)
    spend_by_channel: dict[str, float] = defaultdict(float)
    for campaign in campaigns:
        spend_by_channel[campaign["channel"]] += campaign_spend(
            float(campaign["daily_budget_usd"]), days)
    channels = set(calls_by_channel) | {c for c, amount in spend_by_channel.items() if amount > 0}
    table = [
        build_row(CHANNEL_LABELS.get(channel, channel),
                  _area_kind(spend_by_channel[channel], bool(campaigns)),
                  spend_by_channel[channel], _tally(calls_by_channel[channel]), all_share)
        for channel in channels
    ]
    return sort_rows(table)


def _location_rows(rows: list[Call], campaigns: list[dict[str, Any]],
                   locations: list[dict[str, Any]], days: int,
                   all_share: float) -> list[SpendRow]:
    """Build the location table with the estimated spend split (data-model.md "Tables"
    Location rows; FR-115, FR-116, FR-117).

    Each paid campaign's spend is split across locations by its share of calls at each
    location. Budgeted campaigns without calls go to a "Not linked to a location" row.

    Args:
        rows: The call set.
        campaigns: Loaded campaigns.
        locations: Loaded locations.
        days: Days in the period.
        all_share: Non-lead share across all calls, for the tag.

    Returns:
        Location rows in display order (FR-118).
    """
    names = {loc["location_id"]: loc["name"] for loc in locations}

    def label_of(call: Call) -> str:
        """Location name of a call, or "Unknown location"."""
        return names.get(call["location_id"], UNKNOWN_LOCATION)

    calls_by_label: dict[str, list[Call]] = defaultdict(list)
    calls_by_campaign: dict[str, list[Call]] = defaultdict(list)
    for call in rows:
        calls_by_label[label_of(call)].append(call)
        if call.get("campaign_id"):
            calls_by_campaign[call["campaign_id"]].append(call)

    spend_by_label: dict[str, float] = defaultdict(float)
    not_linked = 0.0
    for campaign in campaigns:
        amount = campaign_spend(float(campaign["daily_budget_usd"]), days)
        if amount <= 0:
            continue
        campaign_calls = calls_by_campaign.get(campaign["campaign_id"], [])
        if not campaign_calls:
            not_linked += amount
            continue
        per_label = Counter(label_of(call) for call in campaign_calls)
        for label, count in per_label.items():
            spend_by_label[label] += amount * count / len(campaign_calls)

    table = [
        build_row(label, _area_kind(spend_by_label[label], bool(campaigns)),
                  spend_by_label[label], _tally(calls), all_share)
        for label, calls in calls_by_label.items()
    ]
    if not_linked:
        table.append(build_row(NOT_LINKED_LOCATION, RowKind.paid_no_calls, not_linked,
                               _Tally(), all_share))
    return sort_rows(table)


def _chart(campaign_rows: list[SpendRow]) -> list[ChartBar]:
    """One bar per campaign with spend, in table order (data-model.md "Chart bars"; FR-117a).

    Args:
        campaign_rows: The campaign table in display order.

    Returns:
        Bars split into spend on non-leads and other spend.
    """
    bars: list[ChartBar] = []
    for row in campaign_rows:
        if row.spend:
            non_lead = row.spend_on_non_leads.value or 0.0
            bars.append(ChartBar(label=row.label, non_lead_spend=non_lead,
                                 other_spend=row.spend - non_lead))
    return bars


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
    period = compute_period(rows, zones_by_location(locations))
    if period is None:
        return SpendView(version_mode=version_mode, has_data=False, empty_message=EMPTY_MESSAGE,
                         campaigns=[], channels=[], locations=[], chart=[],
                         location_caption=LOCATION_CAPTION)
    all_tally = _tally(rows)
    all_share = _with_confidence(
        figure(all_tally.non_leads, all_tally.calls, "calls", NO_CALLS_NOTE),
        all_tally.calls, all_tally.missing)
    share_value = all_share.value or 0.0
    campaign_rows = _campaign_rows(rows, campaigns, period.days, share_value)
    return SpendView(
        version_mode=version_mode,
        has_data=True,
        period=period,
        totals=_totals(campaign_rows, bool(campaigns), all_share),
        campaigns=campaign_rows,
        channels=_channel_rows(rows, campaigns, period.days, share_value),
        locations=_location_rows(rows, campaigns, locations, period.days, share_value),
        chart=_chart(campaign_rows),
        location_caption=LOCATION_CAPTION,
    )
