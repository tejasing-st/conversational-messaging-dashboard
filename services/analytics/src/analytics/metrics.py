"""Dashboard metric calculations (data-model.md "Derived metrics").

All functions are pure: they take call versions and campaigns as Ingestion returns them
(JSON dictionaries) and return results, so they can be tested without any HTTP.

Owner decisions: the outcome breakdown always lists all six outcomes in a fixed order; calls
by campaign groups known campaigns by ID, sorted by count (ties by name), then "No campaign"
and "Unknown campaign" last, with every unmatched ID in one "Unknown campaign" group.
"""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any

from analytics.confidence import confidence
from analytics.local_time import Zones, local_date, zones_by_location
from analytics.models import (
    DayCount,
    LabeledCount,
    MetricsSummary,
    NullableNumberWithNote,
    VersionMode,
)

NO_CAMPAIGN = "No campaign"
UNKNOWN_CAMPAIGN = "Unknown campaign"
UNKNOWN_OUTCOME = "Unknown / not yet classified"
NO_CALLS_NOTE = "No calls yet"
NO_BOOKED_CALLS_NOTE = "No booked calls yet"
NO_ANSWERED_CALLS_NOTE = "No answered calls yet"

# Outcome codes in display order with their display names (spec FR-020a); None = empty outcome.
OUTCOMES: list[tuple[str | None, str]] = [
    ("booked", "Booked"),
    ("qualified_lead", "Qualified lead"),
    ("not_qualified", "Not qualified"),
    ("missed", "Missed"),
    ("voicemail", "Voicemail"),
    (None, UNKNOWN_OUTCOME),
]

Call = dict[str, Any]


def _when(text: str) -> datetime:
    """Parse an ISO 8601 timestamp from Ingestion as a UTC datetime.

    Args:
        text: Timestamp text, e.g. "2026-10-12T22:01:06Z".

    Returns:
        The timestamp in UTC (a value without a zone is taken as UTC).
    """
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def latest_versions(calls: list[Call]) -> list[Call]:
    """Keep only the latest version of each call (greatest updated_at per call_id).

    Args:
        calls: Every stored call version.

    Returns:
        One call version per call_id.
    """
    newest: dict[str, tuple[datetime, Call]] = {}
    for call in calls:
        when = _when(call["updated_at"])
        current = newest.get(call["call_id"])
        if current is None or when > current[0]:
            newest[call["call_id"]] = (when, call)
    return [call for _, call in newest.values()]


def campaign_label(campaign_id: str | None, names: dict[str, str]) -> str:
    """Return the label shown for a call's campaign (spec FR-010, FR-010a, FR-010b).

    Args:
        campaign_id: The call's campaign ID, possibly empty.
        names: Currently loaded campaign names keyed by campaign ID.

    Returns:
        The campaign name, "No campaign" or "Unknown campaign".
    """
    if not campaign_id:
        return NO_CAMPAIGN
    return names.get(campaign_id, UNKNOWN_CAMPAIGN)


def _ratio(numerator: float, denominator: int, label: str, note: str,
           missing: int = 0) -> NullableNumberWithNote:
    """Build a rate or average with its caption parts; empty with a note if nothing to divide.

    Args:
        numerator: Top of the calculation.
        denominator: Count of calls to divide by.
        label: Plain name of the denominator.
        note: Message to show when the denominator is zero.
        missing: How many of the denominator's calls have an empty outcome (spec 3 badge).

    Returns:
        The value with numerator, denominator, label (FR-022) and confidence (spec 3 FR-225).
    """
    if denominator == 0:
        return NullableNumberWithNote(value=None, numerator=numerator, denominator=0,
                                      denominator_label=label, note=note)
    return NullableNumberWithNote(value=numerator / denominator, numerator=numerator,
                                  denominator=denominator, denominator_label=label,
                                  confidence=confidence(denominator, missing))


def _missing(calls: list[Call]) -> int:
    """Count calls with an empty outcome (spec 3 confidence; missed and voicemail are outcomes)."""
    return sum(1 for call in calls if not call.get("outcome"))


def _outcome_breakdown(calls: list[Call]) -> list[LabeledCount]:
    """Count and share of every outcome, in fixed order (FR-011, FR-014).

    Args:
        calls: The calls being counted.

    Returns:
        One entry per outcome, shares divided by all calls.
    """
    total = len(calls)
    counts = Counter(call.get("outcome") or None for call in calls)
    badge = confidence(total, counts.get(None, 0))
    return [
        LabeledCount(label=label, count=counts.get(code, 0),
                     share=counts.get(code, 0) / total, denominator=total, confidence=badge)
        for code, label in OUTCOMES
    ]


def _calls_by_day(calls: list[Call], zones: Zones | None = None) -> list[DayCount]:
    """Calls per local start date, with empty days filled as 0 (FR-016).

    Args:
        calls: The calls being counted.
        zones: Location ID to timezone; a call with no known zone uses its UTC date.

    Returns:
        One entry per day from the first to the last call date.
    """
    counts: Counter[date] = Counter(local_date(call, zones) for call in calls)
    days: list[DayCount] = []
    day, last = min(counts), max(counts)
    while day <= last:
        days.append(DayCount(date=day, count=counts.get(day, 0)))
        day += timedelta(days=1)
    return days


def _calls_by_campaign(calls: list[Call], campaigns: list[dict[str, Any]]) -> list[LabeledCount]:
    """Count and share of calls per campaign, plus No campaign and Unknown campaign (FR-017a).

    Args:
        calls: The calls being counted.
        campaigns: Currently loaded campaigns.

    Returns:
        Known campaigns by count (ties by name), then "No campaign", then "Unknown campaign".
    """
    total = len(calls)
    names = {c["campaign_id"]: c["name"] for c in campaigns}
    by_id: Counter[str] = Counter()
    none_count = unknown_count = 0
    for call in calls:
        campaign_id = call.get("campaign_id")
        if not campaign_id:
            none_count += 1
        elif campaign_id in names:
            by_id[campaign_id] += 1
        else:
            unknown_count += 1

    known = sorted(by_id.items(), key=lambda item: (-item[1], names[item[0]], item[0]))
    groups = [(names[campaign_id], count) for campaign_id, count in known]
    if none_count:
        groups.append((NO_CAMPAIGN, none_count))
    if unknown_count:
        groups.append((UNKNOWN_CAMPAIGN, unknown_count))
    badge = confidence(total, _missing(calls))
    return [LabeledCount(label=label, count=count, share=count / total, denominator=total,
                         confidence=badge)
            for label, count in groups]


def compute_summary(
    calls: list[Call],
    campaigns: list[dict[str, Any]],
    version_mode: VersionMode = VersionMode.latest,
    locations: list[dict[str, Any]] | None = None,
) -> MetricsSummary:
    """Compute every dashboard metric (data-model.md "Derived metrics").

    Args:
        calls: Every stored call version from Ingestion.
        campaigns: Every stored campaign from Ingestion.
        version_mode: "latest" counts one version per call; "all" counts every version.
        locations: Every stored location, for local call dates; None counts UTC dates.

    Returns:
        The metrics summary; rates and averages carry their numerator and denominator.
    """
    rows = latest_versions(calls) if version_mode == VersionMode.latest else list(calls)
    total = len(rows)
    answered = sum(1 for call in rows if call["answered"])
    revenue = round(sum(call.get("revenue_usd") or 0.0 for call in rows), 2)
    booked = sum(1 for call in rows if call.get("outcome") == "booked")
    seconds = sum(call["duration_seconds"] for call in rows)
    missing = _missing(rows)
    answered_rows = [call for call in rows if call["answered"]]
    booked_answered = sum(1 for call in answered_rows if call.get("outcome") == "booked")

    return MetricsSummary(
        version_mode=version_mode,
        has_data=total > 0,
        total_calls=total,
        answer_rate=_ratio(answered, total, "calls", NO_CALLS_NOTE, missing),
        booking_rate=_ratio(booked_answered, answered, "answered calls",
                            NO_ANSWERED_CALLS_NOTE if total else NO_CALLS_NOTE,
                            _missing(answered_rows)),
        outcome_breakdown=_outcome_breakdown(rows) if total else [],
        total_revenue=revenue,
        revenue_per_call=_ratio(revenue, total, "calls", NO_CALLS_NOTE, missing),
        average_booking_value=_ratio(revenue, booked, "booked calls",
                                     NO_BOOKED_CALLS_NOTE if total else NO_CALLS_NOTE),
        calls_by_day=_calls_by_day(rows, zones_by_location(locations or [])) if total else [],
        average_duration_seconds=_ratio(seconds, total, "calls", NO_CALLS_NOTE, missing),
        calls_by_campaign=_calls_by_campaign(rows, campaigns) if total else [],
    )
