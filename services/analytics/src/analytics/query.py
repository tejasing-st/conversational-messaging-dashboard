"""Custom-question engine (spec 4 FR-302 to FR-308; research R2 to R4).

Pure functions over call versions, campaigns, locations, conversations and agents as Ingestion
returns them. The engine reuses the Dashboard, Spend and Agents calculations, so an answer
equals the same figure shown on those pages (FR-303). The model never produces numbers: the AI
service only picks a StructuredQuestion from the allowed list, and this module computes it.
"""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta, tzinfo
from typing import Any

from analytics.agents import calls_for_mode
from analytics.confidence import figure_with_confidence
from analytics.history import CHANNEL_LABELS, UNKNOWN_LOCATION
from analytics.local_time import local_date, zones_by_location
from analytics.metrics import NO_CAMPAIGN, OUTCOMES, UNKNOWN_CAMPAIGN, UNKNOWN_OUTCOME
from analytics.models import Figure, Period, RowKind, VersionMode
from analytics.question_presets import QUESTION_GROUPS, quick_questions
from analytics.query_models import (
    AnswerRow,
    DateRange,
    Filters,
    GroupKey,
    MetricOption,
    Option,
    QueryAnswer,
    QueryOptions,
    SortOrder,
    StructuredQuestion,
)
from analytics.scoring import BAND_GOOD, BAND_OK, BAND_POOR, NO_CONVERSATION, rule_band
from analytics.spend import (
    KIND_NOTES,
    NOT_LINKED_LOCATION,
    _campaign_rows,
    _channel_rows,
    _costs,
    _dash,
    _location_rows,
    _tally,
    _totals,
    _with_confidence,
    compute_period,
    figure,
)

Row = dict[str, Any]

NO_CALLS_NOTE = "No calls yet"
NO_ANSWERED_NOTE = "No answered calls yet"
NO_BOOKED_NOTE = "No booked calls yet"
NO_AGENT = "No agent"
ALL_CALLS = "All calls"
NO_DATA_MESSAGE = "No calls loaded yet. Upload a calls file to ask questions."
SPEND_METRICS = {"spend", "cost_per_call", "cost_per_lead", "cost_per_booking", "return_on_spend"}
ANSWERED_METRICS = {"booking_rate", "lead_rate", "good_share", "ok_share", "poor_share",
                    "no_conversation_share"}
AGENT_GROUPS = {"agent", "agent_type"}
UNTRACKED_SPEND = {"agent": "agent", "agent_type": "agent type", "outcome": "outcome"}
AGENT_TYPES = [("human", "Human"), ("ai", "AI"), ("unknown", "Type unknown")]
OUTCOME_OPTIONS = [(code or "unknown", label) for code, label in OUTCOMES]
EXAMPLES = [
    "Which channel had the highest booking rate?",
    "How many calls from each location were not qualified last month?",
    "What was the cost per lead for each campaign?",
]


@dataclass(frozen=True)
class MetricDef:
    """One allowed metric: label, display kind, default denominator and a plain description."""

    key: str
    label: str
    kind: str
    denominator_label: str | None
    description: str


METRICS: dict[str, MetricDef] = {m.key: m for m in [
    MetricDef("calls", "Calls", "count", None, "Number of calls"),
    MetricDef("answered", "Answered calls", "count", None, "Number of answered calls"),
    MetricDef("answer_rate", "Answer rate", "percent", "calls", "Answered calls out of all calls"),
    MetricDef("booking_rate", "Booking rate", "percent", "answered calls",
              "Booked calls out of answered calls"),
    MetricDef("lead_rate", "Lead rate", "percent", "answered calls",
              "Booked and qualified-lead calls out of answered calls"),
    MetricDef("non_lead_share", "Not qualified share", "percent", "calls",
              "Not qualified calls out of all calls (out of answered calls by agent)"),
    MetricDef("revenue", "Revenue", "money", None, "Booked revenue"),
    MetricDef("revenue_per_call", "Revenue per call", "money", "calls",
              "Revenue divided by all calls"),
    MetricDef("average_booking_value", "Average booking value", "money", "booked calls",
              "Revenue divided by booked calls"),
    MetricDef("average_duration", "Average call length", "seconds", "calls",
              "Average call length"),
    MetricDef("spend", "Spend", "money", None, "Estimated spend: daily budget × days"),
    MetricDef("cost_per_call", "Cost per call", "money", "calls", "Spend divided by calls"),
    MetricDef("cost_per_lead", "Cost per lead", "money", "leads", "Spend divided by leads"),
    MetricDef("cost_per_booking", "Cost per booking", "money", "bookings",
              "Spend divided by bookings"),
    MetricDef("return_on_spend", "Return on spend", "ratio", "spend",
              "Booked revenue per $1 of spend"),
    MetricDef("good_share", "Good share", "percent", "answered calls",
              "Answered calls the scoring rules rate Good"),
    MetricDef("ok_share", "OK share", "percent", "answered calls",
              "Answered calls the scoring rules rate OK"),
    MetricDef("poor_share", "Poor share", "percent", "answered calls",
              "Answered calls the scoring rules rate Poor"),
    MetricDef("no_conversation_share", "No conversation share", "percent", "answered calls",
              "Answered calls with no conversation data"),
]}
GROUP_LABELS = {"none": "No grouping", "campaign": "Campaign", "channel": "Channel",
                "location": "Location", "agent": "Agent", "agent_type": "Agent type",
                "outcome": "Outcome", "day": "Day", "week": "Week"}
_BAND_OF = {"good_share": BAND_GOOD, "ok_share": BAND_OK, "poor_share": BAND_POOR,
            "no_conversation_share": NO_CONVERSATION}


class QueryError(Exception):
    """A filter key that isn't in the loaded data (answered as 422 naming the field)."""

    def __init__(self, field: str, message: str) -> None:
        """Create the error.

        Args:
            field: The filter field, e.g. "campaigns".
            message: Plain message naming the field and the unknown keys.
        """
        super().__init__(message)
        self.field = field
        self.message = message


@dataclass
class _Context:
    """Lookups shared by one computation."""

    campaign_names: dict[str, str]
    location_names: dict[str, str]
    agent_names: dict[str, str]
    agent_types: dict[str, str]
    conversations: dict[str, Row]
    zones: dict[str, tzinfo]


def _day(call: Row, ctx: "_Context") -> date:
    """Local start date of a call (its location's timezone; UTC when unknown)."""
    return local_date(call, ctx.zones)


def _fmt_date(day: date) -> str:
    """Format a date like "Oct 11, 2026"."""
    return f"{day:%b} {day.day}, {day.year}"


def _week(day: date) -> date:
    """Monday of the day's week."""
    return day - timedelta(days=day.weekday())


def _agent_type(call: Row, ctx: _Context) -> str:
    """human, ai or unknown for a call with an agent; "none" without one."""
    if not call.get("agent_id"):
        return "none"
    return ctx.agent_types.get(call["agent_id"], "unknown")


def _group_of(group: str, ctx: _Context) -> Callable[[Row], tuple[str, str]]:
    """Return a function giving (key, label) of a call's group."""
    type_labels = dict(AGENT_TYPES) | {"none": NO_AGENT}
    outcome_labels = dict(OUTCOME_OPTIONS)

    def campaign(call: Row) -> tuple[str, str]:
        """Campaign group: known campaign, "No campaign" or "Unknown campaign"."""
        cid = call.get("campaign_id")
        if not cid:
            return "none", NO_CAMPAIGN
        if cid in ctx.campaign_names:
            return cid, ctx.campaign_names[cid]
        return "unknown", UNKNOWN_CAMPAIGN

    def location(call: Row) -> tuple[str, str]:
        """Location group; unlisted locations share one row."""
        lid = call["location_id"]
        if lid in ctx.location_names:
            return lid, ctx.location_names[lid]
        return "unknown", UNKNOWN_LOCATION

    def agent(call: Row) -> tuple[str, str]:
        """Agent group: name or ID; calls with no agent share one row."""
        aid = call.get("agent_id")
        if not aid:
            return "none", NO_AGENT
        return aid, ctx.agent_names.get(aid) or aid

    def week(call: Row) -> tuple[str, str]:
        """Monday-start week."""
        monday = _week(_day(call, ctx))
        return monday.isoformat(), f"Week of {_fmt_date(monday)}"

    return {
        "none": lambda c: ("all", ALL_CALLS),
        "campaign": campaign,
        "channel": lambda c: (c["marketing_channel"],
                              CHANNEL_LABELS.get(c["marketing_channel"], c["marketing_channel"])),
        "location": location,
        "agent": agent,
        "agent_type": lambda c: (_agent_type(c, ctx), type_labels[_agent_type(c, ctx)]),
        "outcome": lambda c: (c.get("outcome") or "unknown",
                              outcome_labels.get(c.get("outcome") or "unknown", UNKNOWN_OUTCOME)),
        "day": lambda c: (_day(c, ctx).isoformat(), _fmt_date(_day(c, ctx))),
        "week": week,
    }[group]


def _missing(calls: list[Row]) -> int:
    """Calls with an empty outcome (spec 3 confidence)."""
    return sum(1 for c in calls if not c.get("outcome"))


def _plain_figure(metric: str, calls: list[Row], group: str, ctx: _Context) -> Figure:
    """Compute a metric that does not use spend, as the Dashboard and Agents pages do."""
    total = len(calls)
    answered = [c for c in calls if c["answered"]]
    outcomes = [c.get("outcome") for c in answered]
    if metric == "calls":
        return Figure(value=total)
    if metric == "answered":
        return Figure(value=len(answered))
    if metric == "answer_rate":
        return figure_with_confidence(len(answered), total, "calls", NO_CALLS_NOTE, total,
                                      _missing(calls))
    if metric == "non_lead_share" and group not in AGENT_GROUPS:
        count = sum(1 for c in calls if c.get("outcome") == "not_qualified")
        return figure_with_confidence(count, total, "calls", NO_CALLS_NOTE, total,
                                      _missing(calls))
    if metric in ANSWERED_METRICS or metric == "non_lead_share":
        if metric in _BAND_OF:
            band = _BAND_OF[metric]
            count = sum(1 for c in answered
                        if rule_band(c, ctx.conversations.get(c["call_id"])) == band)
        elif metric == "booking_rate":
            count = outcomes.count("booked")
        elif metric == "lead_rate":
            count = outcomes.count("booked") + outcomes.count("qualified_lead")
        else:
            count = outcomes.count("not_qualified")
        return figure_with_confidence(count, len(answered), "answered calls", NO_ANSWERED_NOTE,
                                      len(answered), _missing(answered))
    revenue = round(sum(c.get("revenue_usd") or 0.0 for c in calls), 2)
    if metric == "revenue":
        return Figure(value=revenue)
    if metric == "revenue_per_call":
        return figure_with_confidence(revenue, total, "calls", NO_CALLS_NOTE, total,
                                      _missing(calls))
    if metric == "average_booking_value":
        booked = sum(1 for c in calls if c.get("outcome") == "booked")
        return figure_with_confidence(revenue, booked, "booked calls",
                                      NO_BOOKED_NOTE if total else NO_CALLS_NOTE, booked, 0)
    seconds = sum(c["duration_seconds"] for c in calls)
    return figure_with_confidence(seconds, total, "calls", NO_CALLS_NOTE, total, _missing(calls))


def _row_figure(metric: str, row: Any) -> Figure:
    """Pick a spend metric's figure from a SpendRow or SpendTotals."""
    if metric == "spend":
        return Figure(value=row.spend, note=row.spend_note)
    return getattr(row, metric)


def _spend_rows(metric: str, group: str, calls: list[Row], all_calls: list[Row],
                campaigns: list[Row], loaded_campaigns: list[Row], locations: list[Row],
                filters: Filters, days: int, period: Period,
                ctx: _Context) -> list[tuple[str, str, Figure]]:
    """Rows for spend-based metrics (research R4)."""
    if group in UNTRACKED_SPEND:
        note = f"Spend isn't tracked by {UNTRACKED_SPEND[group]}"
        grouped = _grouped(calls, group, ctx)
        return [(key, label, _dash(note)) for key, label, _ in grouped]
    tally = _tally(calls)
    share = tally.non_leads / tally.calls if tally.calls else 0.0
    if group == "none":
        rows = _campaign_rows(calls, campaigns, days, share)
        all_share = figure(tally.non_leads, tally.calls, "calls", NO_CALLS_NOTE)
        totals = _totals(rows, bool(loaded_campaigns), all_share)
        return [("all", ALL_CALLS, _row_figure(metric, totals))]
    if group in ("campaign", "channel", "location"):
        if group == "campaign":
            table = _campaign_rows(calls, campaigns, days, share)
            keys = {name: cid for cid, name in ctx.campaign_names.items()}
            keys |= {NO_CAMPAIGN: "none", UNKNOWN_CAMPAIGN: "unknown"}
        elif group == "channel":
            table = _channel_rows(calls, campaigns, days, share)
            keys = {label: key for key, label in CHANNEL_LABELS.items()}
        else:
            # Location spend is split by each campaign's calls at each location, so it is worked
            # out over the calls before the location filter, then the chosen rows are kept.
            base = calls if not filters.locations else all_calls
            table = _location_rows(base, campaigns, locations, days, share)
            keys = {name: lid for lid, name in ctx.location_names.items()}
            keys |= {UNKNOWN_LOCATION: "unknown", NOT_LINKED_LOCATION: "not_linked"}
            if filters.locations:
                wanted = {ctx.location_names.get(lid, UNKNOWN_LOCATION) for lid in filters.locations}
                table = [r for r in table if r.label in wanted]
        return [(keys.get(r.label, r.label), r.label, _row_figure(metric, r)) for r in table]
    budget = sum(float(c["daily_budget_usd"]) for c in campaigns
                 if float(c["daily_budget_usd"]) > 0)
    out = []
    for key, label, group_calls in _grouped(calls, group, ctx):
        if group == "day":
            row_days = 1
        else:
            monday = date.fromisoformat(key)
            row_days = sum(1 for i in range(7)
                           if period.start <= monday + timedelta(days=i) <= period.end)
        out.append((key, label, _budget_figure(metric, budget * row_days, group_calls,
                                               bool(loaded_campaigns))))
    return out


def _budget_figure(metric: str, spend: float, calls: list[Row], loaded: bool) -> Figure:
    """Spend or a cost figure for a day or week row."""
    if not loaded:
        return _dash(KIND_NOTES[RowKind.no_campaigns_loaded])
    if spend <= 0:
        return Figure(value=0.0) if metric == "spend" else _dash(KIND_NOTES[RowKind.no_paid_campaigns])
    if metric == "spend":
        return Figure(value=spend)
    tally = _tally(calls)
    return _with_confidence(_costs(spend, tally)[metric], tally.calls, tally.missing)


def _grouped(calls: list[Row], group: str, ctx: _Context) -> list[tuple[str, str, list[Row]]]:
    """Group calls by a grouping; (key, label, calls) in first-seen order."""
    key_of = _group_of(group, ctx)
    groups: dict[str, list[Row]] = defaultdict(list)
    labels: dict[str, str] = {}
    for call in calls:
        key, label = key_of(call)
        groups[key].append(call)
        labels[key] = label
    return [(key, labels[key], rows) for key, rows in groups.items()]


def _known_keys(calls: list[Row], campaigns: list[Row], locations: list[Row]) -> dict[str, set[str]]:
    """Filter keys that exist in the loaded data, by field."""
    return {
        "campaigns": {c["campaign_id"] for c in campaigns}
        | {c["campaign_id"] for c in calls if c.get("campaign_id")} | {"none"},
        "channels": set(CHANNEL_LABELS) | {c["marketing_channel"] for c in calls},
        "locations": {loc["location_id"] for loc in locations} | {c["location_id"] for c in calls},
        "agent_types": {key for key, _ in AGENT_TYPES},
        "outcomes": {key for key, _ in OUTCOME_OPTIONS},
    }


def _check_filters(filters: Filters, known: dict[str, set[str]]) -> None:
    """Raise QueryError for the first filter field holding a key not in the data."""
    for field, keys in known.items():
        unknown = [k for k in getattr(filters, field) if k not in keys]
        if unknown:
            raise QueryError(field, f"Unknown {field[:-1].replace('_', ' ')}: "
                                    f"{', '.join(unknown)}.")


def _apply_filters(calls: list[Row], filters: Filters, ctx: _Context, *,
                   skip_locations: bool = False) -> list[Row]:
    """Keep the calls that match every filter."""
    def keep(call: Row) -> bool:
        """True when the call passes every filter."""
        day = _day(call, ctx)
        if filters.date_from and day < filters.date_from:
            return False
        if filters.date_to and day > filters.date_to:
            return False
        if filters.campaigns and (call.get("campaign_id") or "none") not in filters.campaigns:
            return False
        if filters.channels and call["marketing_channel"] not in filters.channels:
            return False
        if filters.locations and not skip_locations and call["location_id"] not in filters.locations:
            return False
        if filters.agent_types and _agent_type(call, ctx) not in filters.agent_types:
            return False
        if filters.outcomes and (call.get("outcome") or "unknown") not in filters.outcomes:
            return False
        if filters.answered is not None and bool(call["answered"]) != filters.answered:
            return False
        return True

    return [c for c in calls if keep(c)]


def _filter_campaigns(campaigns: list[Row], filters: Filters) -> list[Row]:
    """Campaigns counted for spend: narrowed by the campaign and channel filters only."""
    out = campaigns
    if filters.campaigns:
        out = [c for c in out if c["campaign_id"] in filters.campaigns]
    if filters.channels:
        out = [c for c in out if c["channel"] in filters.channels]
    return out


def _denominator(metric: str, group: str) -> str | None:
    """Plain denominator of a metric for a grouping (non-lead share follows the grouping)."""
    if metric == "non_lead_share" and group in AGENT_GROUPS:
        return "answered calls"
    return METRICS[metric].denominator_label


def _filter_words(filters: Filters, ctx: _Context) -> list[str]:
    """Plain words for each filter other than dates."""
    words = []
    if filters.campaigns:
        names = [NO_CAMPAIGN if k == "none" else ctx.campaign_names.get(k, k)
                 for k in filters.campaigns]
        words.append("campaign: " + ", ".join(names))
    if filters.channels:
        words.append("channel: " + ", ".join(CHANNEL_LABELS.get(k, k) for k in filters.channels))
    if filters.locations:
        words.append("location: " + ", ".join(ctx.location_names.get(k, k)
                                              for k in filters.locations))
    if filters.agent_types:
        labels = dict(AGENT_TYPES)
        words.append("agent type: " + ", ".join(labels[k] for k in filters.agent_types))
    if filters.outcomes:
        labels = dict(OUTCOME_OPTIONS)
        words.append("outcome: " + ", ".join(labels[k] for k in filters.outcomes))
    if filters.answered is True:
        words.append("answered calls only")
    elif filters.answered is False:
        words.append("unanswered calls only")
    return words


def _reading(question: StructuredQuestion, period: Period | None, ctx: _Context) -> str:
    """The question in plain words (FR-304)."""
    metric, group, filters = question.metric.value, question.group_by.value, question.filters
    parts = [METRICS[metric].label]
    if group != "none":
        parts.append(f"grouped by {GROUP_LABELS[group].lower()}")
    if (filters.date_from or filters.date_to) and period is not None:
        parts.append(f"{_fmt_date(period.start)} – {_fmt_date(period.end)}")
    elif filters.date_from and filters.date_to:
        # No calls fall in the requested dates, so there is no data period: name what was asked.
        parts.append(f"{_fmt_date(filters.date_from)} – {_fmt_date(filters.date_to)}")
    elif filters.date_from:
        parts.append(f"from {_fmt_date(filters.date_from)}")
    elif filters.date_to:
        parts.append(f"until {_fmt_date(filters.date_to)}")
    else:
        parts.append("all dates")
    parts.append("latest version of each call" if question.version_mode == VersionMode.latest
                 else "every version of each call")
    parts.extend(_filter_words(filters, ctx))
    denominator = _denominator(metric, group)
    if denominator:
        parts.append(f"out of {denominator}")
    return " · ".join(parts)


def _sorted(rows: list[AnswerRow], question: StructuredQuestion) -> list[AnswerRow]:
    """Order rows (dates oldest first; others by value, empty values last) and apply the limit."""
    if question.group_by in (GroupKey.day, GroupKey.week):
        ordered = sorted(rows, key=lambda r: r.key)
    else:
        sign = -1 if question.sort == SortOrder.highest else 1
        ordered = sorted(rows, key=lambda r: (r.value.value is None,
                                              sign * (r.value.value or 0), r.label.casefold()))
    return ordered[:question.limit] if question.limit else ordered


def _context(campaigns: list[Row], locations: list[Row], conversations: list[Row],
             agents: list[Row]) -> _Context:
    """Build the lookups for one computation."""
    return _Context(
        campaign_names={c["campaign_id"]: c["name"] for c in campaigns},
        location_names={loc["location_id"]: loc["name"] for loc in locations},
        agent_names={a["agent_id"]: a.get("name") or a["agent_id"] for a in agents},
        agent_types={a["agent_id"]: a["type"] for a in agents},
        conversations={c["call_id"]: c for c in conversations},
        zones=zones_by_location(locations),
    )


def compute_query(question: StructuredQuestion, calls: list[Row], campaigns: list[Row],
                  locations: list[Row], conversations: list[Row],
                  agents: list[Row]) -> QueryAnswer:
    """Answer a structured question from the loaded data (FR-303).

    Args:
        question: The allowed-list question.
        calls: Every stored call version.
        campaigns: Every stored campaign.
        locations: Every stored location.
        conversations: Every stored conversation (for Good / OK / Poor shares).
        agents: Every stored agent (for agent names and types).

    Returns:
        The reading, rows with numerators, denominators and confidence, and notes.

    Raises:
        QueryError: When a filter key isn't in the loaded data.
    """
    ctx = _context(campaigns, locations, conversations, agents)
    metric, group, filters = question.metric.value, question.group_by.value, question.filters
    counted = calls_for_mode(calls, question.version_mode)
    data_period = compute_period(counted, ctx.zones)
    base = dict(question=question, metric_label=METRICS[metric].label,
                metric_kind=METRICS[metric].kind, denominator_label=_denominator(metric, group))
    if data_period is None:
        return QueryAnswer(**base, reading=_reading(question, None, ctx), rows=[],
                           has_rows=False, empty_message=NO_DATA_MESSAGE)
    _check_filters(filters, _known_keys(counted, campaigns, locations))
    data_range = DateRange(start=data_period.start, end=data_period.end)
    start = max(filters.date_from or data_period.start, data_period.start)
    end = min(filters.date_to or data_period.end, data_period.end)
    period = Period(start=start, end=end, days=(end - start).days + 1) if start <= end else None
    matched = _apply_filters(counted, filters, ctx)
    if not matched or period is None:
        message = (f"No calls match this question. The data covers {_fmt_date(data_range.start)}"
                   f" – {_fmt_date(data_range.end)}.")
        return QueryAnswer(**base, reading=_reading(question, period, ctx), rows=[],
                           has_rows=False, empty_message=message, data_range=data_range)

    notes: list[str] = []
    if metric in SPEND_METRICS:
        narrowing = [name for name, on in (
            ("outcome", bool(filters.outcomes)), ("agent type", bool(filters.agent_types)),
            ("answered", filters.answered is not None),
            ("location", bool(filters.locations) and group != "location")) if on]
        if narrowing:
            notes.append(f"Spend counts whole campaigns; the {', '.join(narrowing)} filter "
                         "narrows calls only.")
        if group in UNTRACKED_SPEND:
            notes.append(f"Spend isn't tracked by {UNTRACKED_SPEND[group]}")
        unlocated = _apply_filters(counted, filters, ctx, skip_locations=True)
        triples = _spend_rows(metric, group, matched, unlocated,
                              _filter_campaigns(campaigns, filters), campaigns, locations,
                              filters, period.days, period, ctx)
    else:
        triples = [(key, label, _plain_figure(metric, rows, group, ctx))
                   for key, label, rows in _grouped(matched, group, ctx)]
    rows = _sorted([AnswerRow(key=k, label=lbl, value=fig) for k, lbl, fig in triples], question)
    return QueryAnswer(**base, reading=_reading(question, period, ctx), rows=rows, has_rows=True,
                       data_range=data_range,
                       period=period if metric in SPEND_METRICS else None, notes=notes)


def query_options(calls: list[Row], campaigns: list[Row], locations: list[Row],
                  agents: list[Row]) -> QueryOptions:
    """The allowed list, known names and data range (spec 4 contracts/analytics.md).

    Args:
        calls: Every stored call version.
        campaigns: Every stored campaign.
        locations: Every stored location.
        agents: Every stored agent.

    Returns:
        Options for the reading panel and the AI reader.
    """
    latest = calls_for_mode(calls, VersionMode.latest)
    period = compute_period(latest, zones_by_location(locations))
    campaign_opts = [Option(key=c["campaign_id"], label=c["name"]) for c in campaigns]
    if any(not c.get("campaign_id") for c in latest):
        campaign_opts.append(Option(key="none", label=NO_CAMPAIGN))
    channels = sorted({c["marketing_channel"] for c in latest}
                      | {c["channel"] for c in campaigns})
    names = {a["agent_id"]: a.get("name") or a["agent_id"] for a in agents}
    agent_ids = sorted(set(names) | {c["agent_id"] for c in latest if c.get("agent_id")})
    return QueryOptions(
        metrics=[MetricOption(key=m.key, label=m.label, kind=m.kind,
                              denominator_label=m.denominator_label, description=m.description)
                 for m in METRICS.values()],
        groupings=[Option(key=k, label=v) for k, v in GROUP_LABELS.items()],
        campaigns=campaign_opts,
        channels=[Option(key=c, label=CHANNEL_LABELS.get(c, c)) for c in channels],
        locations=[Option(key=loc["location_id"], label=loc["name"]) for loc in locations],
        agents=[Option(key=a, label=names.get(a, a)) for a in agent_ids],
        agent_types=[Option(key=k, label=v) for k, v in AGENT_TYPES],
        outcomes=[Option(key=k, label=v) for k, v in OUTCOME_OPTIONS],
        data_range=DateRange(start=period.start, end=period.end) if period else None,
        examples=EXAMPLES,
        quick_questions=quick_questions(EXAMPLES),
        question_groups=QUESTION_GROUPS,
    )
