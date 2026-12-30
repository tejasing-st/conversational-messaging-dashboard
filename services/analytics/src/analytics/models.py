"""Response models for the Analytics service.

Shapes follow contracts/analytics.openapi.yaml.
"""

import datetime as dt
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class VersionMode(str, Enum):
    """Which call versions the metrics count (spec FR-018)."""

    latest = "latest"
    all = "all"


class ConfidenceLevel(str, Enum):
    """How far a rate can be trusted (spec 3 FR-225)."""

    high = "High"
    medium = "Medium"
    low = "Low"


class Confidence(BaseModel):
    """Confidence badge for a shown rate (spec 3 FR-225 to FR-227; research R6).

    Absent (null) on a figure whose value is null.
    """

    level: ConfidenceLevel
    reason: str = Field(description='Plain reason, e.g. "Low: based on 22 calls"')
    calls: int = Field(description="Calls behind the rate")
    missing_outcome: int = Field(description="How many of those calls have an empty outcome")


class NullableNumberWithNote(BaseModel):
    """A rate or average with the parts needed for its caption (spec FR-022)."""

    value: float | None = Field(description="The value, or null when the denominator is zero")
    numerator: float | None = Field(
        default=None, description="Top of the calculation, e.g. answered calls or total revenue"
    )
    denominator: int | None = Field(
        default=None, description="Count the value is divided by, e.g. total or booked calls"
    )
    denominator_label: str | None = Field(
        default=None, description='Plain name of the denominator, e.g. "calls", "booked calls"'
    )
    note: str | None = Field(
        default=None, description="Plain reason when value is null, e.g. no booked calls"
    )
    confidence: Confidence | None = Field(default=None, description="Spec 3 badge; optional")


class LabeledCount(BaseModel):
    """A count and share for one group (an outcome or a campaign)."""

    label: str
    count: int
    share: float = Field(description="Fraction of total_calls, 0-1")
    denominator: int = Field(description="total_calls the share is computed from (FR-022)")
    confidence: Confidence | None = Field(default=None, description="Spec 3 badge; optional")


class DayCount(BaseModel):
    """Calls started on one local date (the location's timezone; UTC when unknown)."""

    date: dt.date = Field(description="Local date of started_at at the call's location")
    count: int


class MetricsSummary(BaseModel):
    """Core dashboard metrics for one version mode (spec FR-012 to FR-017a)."""

    version_mode: VersionMode
    has_data: bool = Field(description="False when no calls are loaded")
    total_calls: int
    answer_rate: NullableNumberWithNote
    booking_rate: NullableNumberWithNote = Field(
        description="Booked calls out of answered calls (FR-012a), the same rule as Agents, "
                    "Paths and Ask")
    outcome_breakdown: list[LabeledCount]
    total_revenue: float
    revenue_per_call: NullableNumberWithNote
    average_booking_value: NullableNumberWithNote
    calls_by_day: list[DayCount]
    average_duration_seconds: NullableNumberWithNote
    calls_by_campaign: list[LabeledCount]


class Problem(BaseModel):
    """Shared error shape for all services."""

    message: str
    details: dict[str, Any] | None = None


class CallVersionView(BaseModel):
    """One version of a call, ready to display (spec FR-019)."""

    updated_at: str = Field(description="Update time of this version (ISO 8601, UTC)")
    fields: dict[str, str] = Field(
        description="Plain field labels mapped to display text, in display order; campaign and "
        'location shown by name ("No campaign", "Unknown campaign", "Unknown location")'
    )
    changed_fields: list[str] = Field(
        description="Labels of fields whose stored value differs from the previous version "
        "(empty for the first)"
    )


class CallHistory(BaseModel):
    """Every version of one call in update-time order."""

    call_id: str
    versions: list[CallVersionView]
    has_conversation: bool = Field(
        default=False, description="True when conversation data exists for this call (spec 4)")


# Spend view models (spec 2; specs/002-spend-nonlead-view/contracts/analytics-spend.openapi.yaml).


class Figure(BaseModel):
    """A computed value with what it was divided by (spec 2 FR-120).

    value is null when the UI shows "—"; note then says why in plain language.
    """

    value: float | None = Field(description="The value, or null when shown as a dash")
    numerator: float | None = Field(default=None, description="e.g. spend or non-lead calls")
    denominator: float | None = Field(
        default=None, description="e.g. calls, leads, bookings, or spend for return on spend"
    )
    denominator_label: str | None = Field(
        default=None, description='Plain name of the denominator, e.g. "leads"'
    )
    note: str | None = Field(default=None, description="Plain reason when value is null")
    confidence: Confidence | None = Field(default=None, description="Spec 3 badge; optional")


class RowKind(str, Enum):
    """What a spend table row stands for; drives its dash rules (data-model.md "Row kinds")."""

    paid = "paid"
    paid_no_calls = "paid_no_calls"
    no_budget = "no_budget"
    no_campaign = "no_campaign"
    unknown_campaign = "unknown_campaign"
    no_paid_campaigns = "no_paid_campaigns"
    no_campaigns_loaded = "no_campaigns_loaded"


class SpendRow(BaseModel):
    """One row of the campaign, channel or location table (spec 2 FR-105, FR-110, FR-111)."""

    label: str = Field(description="Campaign name, channel display name or location name")
    kind: RowKind
    spend: float | None = Field(description="US dollars, full precision; null when unknown")
    spend_note: str | None = Field(default=None, description="Shown with a dash when spend is null")
    calls: int
    leads: int = Field(description="Booked plus qualified lead calls")
    bookings: int
    booked_revenue: float
    non_leads: int = Field(description="Not qualified calls")
    cost_per_call: Figure
    cost_per_lead: Figure
    cost_per_booking: Figure
    return_on_spend: Figure = Field(description="Booked revenue per $1 of spend")
    non_lead_share: Figure = Field(description="Fraction 0-1 of all calls in the row")
    spend_on_non_leads: Figure
    above_average_non_leads: bool = Field(description="Spec 2 FR-112a tag")


class SpendTotals(BaseModel):
    """Totals line: paid campaigns only, plus the all-calls non-lead share (FR-108, FR-112)."""

    spend: float | None = Field(description="Null when no campaigns file is loaded")
    spend_note: str | None = None
    calls: int
    leads: int
    bookings: int
    booked_revenue: float
    non_leads: int
    cost_per_call: Figure
    cost_per_lead: Figure
    cost_per_booking: Figure
    return_on_spend: Figure
    non_lead_share: Figure
    spend_on_non_leads: Figure
    all_calls_non_lead_share: Figure
    caption: str


class ChartBar(BaseModel):
    """One campaign bar: spend split into spend on non-leads and the rest (FR-117a)."""

    label: str
    non_lead_spend: float
    other_spend: float


class Period(BaseModel):
    """Days from the first to the last local call start date, both counted (FR-102)."""

    start: dt.date
    end: dt.date
    days: int = Field(ge=1)


class SpendView(BaseModel):
    """Everything the Spend page shows (spec 2)."""

    version_mode: VersionMode
    has_data: bool = Field(description="False when no calls are loaded")
    empty_message: str | None = None
    period: Period | None = None
    totals: SpendTotals | None = None
    campaigns: list[SpendRow]
    channels: list[SpendRow]
    locations: list[SpendRow]
    chart: list[ChartBar]
    location_caption: str


# Agents view models (spec 3; specs/003-agent-analysis-scoring/data-model.md).


class AgentRates(BaseModel):
    """Rates shared by agent groups and agent rows; each is out of answered calls (FR-207)."""

    answered: int = Field(description="Answered calls (versions in all-versions mode)")
    booking_rate: Figure = Field(description="Booked ÷ answered calls")
    lead_rate: Figure = Field(description="(Booked + qualified lead) ÷ answered calls")
    non_lead_share: Figure = Field(description="Not qualified ÷ answered calls")
    good_share: Figure
    ok_share: Figure
    poor_share: Figure
    no_conversation_share: Figure = Field(description="Answered calls with no conversation data")


class AgentGroupSummary(AgentRates):
    """One summary for Human agents, AI agents or Type unknown (FR-207)."""

    label: str
    agents: int = Field(description="Agents in the group, including listed agents with no calls")


class AgentRow(AgentRates):
    """One agent in the agent table (FR-208)."""

    agent_id: str
    label: str = Field(description="Name, or agent_id when there is no name")
    type_label: str = Field(description='"Human", "AI" or "Type unknown"')
    locations: list[str] = Field(description="Location names of the agent's calls")


class AgentsView(BaseModel):
    """Everything the Agents page shows (spec 3 FR-207 to FR-209)."""

    version_mode: VersionMode
    has_data: bool = Field(description="False when no calls are loaded")
    empty_message: str | None = None
    agents_file_loaded: bool
    note: str | None = Field(default=None, description="Plain note, e.g. upload an agents file")
    groups: list[AgentGroupSummary]
    rows: list[AgentRow]
    caption: str


# Paths view models (spec 3; data-model.md).


class AgentTypeFilter(str, Enum):
    """Which agents' calls the Paths page counts (FR-214)."""

    all = "all"
    human = "human"
    ai = "ai"


class PathKind(str, Enum):
    """What a Paths row stands for."""

    path = "path"
    other_paths = "other_paths"
    no_conversation = "no_conversation"


class PathRow(BaseModel):
    """One row of the paths table (FR-210 to FR-212)."""

    kind: PathKind
    label: str = Field(description='Steps in plain words joined by " → ", or the group name')
    steps: list[str] = Field(description="Step display names; empty for the grouped rows")
    answered: int
    bookings: int
    booking_rate: Figure = Field(description="Bookings ÷ answered calls in the row")
    difference_points: float | None = Field(
        description="Booking rate minus the overall booking rate, in percentage points; null for "
        "No conversation data"
    )


class StepRow(BaseModel):
    """Booking rate with and without one step (FR-213)."""

    step: str = Field(description="Step display name")
    with_step: Figure
    without_step: Figure


class PathsView(BaseModel):
    """Everything the Paths page shows (spec 3 FR-210 to FR-214)."""

    version_mode: VersionMode
    agent_type: AgentTypeFilter
    has_data: bool = Field(description="False when no calls are loaded")
    empty_message: str | None = None
    conversations_loaded: bool
    overall_booking_rate: Figure | None = None
    min_calls: int = Field(description="Calls a path needs for its own row (30)")
    paths: list[PathRow]
    steps: list[StepRow]
    caption: str


# Scoring view models (spec 3; data-model.md).


class BandSummary(BaseModel):
    """Band counts and shares of answered calls for one agent group (FR-216)."""

    label: str = Field(description="All agents, Human agents, AI agents or Type unknown")
    answered: int
    good: Figure
    ok: Figure
    poor: Figure
    no_conversation: Figure
    not_answered: int | None = Field(default=None, description="Only on All agents")


class Disagreement(BaseModel):
    """A call where the AI judge's band differs from the rule band (FR-219)."""

    call_id: str
    rule_band: str
    judge_band: str
    reason: str


class JudgeFailure(BaseModel):
    """A call the AI could not score, with the reason."""

    call_id: str
    reason: str


class JudgeSection(BaseModel):
    """The AI judge part of the Scoring page, built from the AI service's verdicts."""

    available: bool = Field(description="False when AI is off or the AI service is unreachable")
    message: str | None = Field(default=None, description="Plain text when not available")
    has_run: bool = False
    sample_size: int = 0
    scored: int = 0
    failed: int = 0
    agreement: Figure | None = Field(
        default=None, description="Agreeing ÷ calls the judge scored, with confidence"
    )
    disagreements: list[Disagreement] = Field(default_factory=list)
    failures: list[JudgeFailure] = Field(default_factory=list)
    note: str


class ScoringView(BaseModel):
    """Everything the Scoring page shows (spec 3 FR-215 to FR-221)."""

    version_mode: VersionMode
    has_data: bool = Field(description="False when no calls are loaded")
    empty_message: str | None = None
    conversations_loaded: bool
    rules_text: str
    summaries: list[BandSummary]
    caption: str
    judge: JudgeSection


class JudgeSampleItem(BaseModel):
    """One call in the AI judge sample (always the latest version; FR-218)."""

    call_id: str
    updated_at: str
    rule_band: str
    agent_type: str | None = Field(description='"human", "ai", or null when unknown')
