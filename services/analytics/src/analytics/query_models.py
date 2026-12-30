"""Shapes for custom questions (spec 4 data-model.md "Query shapes").

A StructuredQuestion is the allowed-list form of a marketer's question. Analytics answers it
with a QueryAnswer computed from the same definitions as the other pages (FR-303).
"""

import datetime as dt
from enum import Enum

from pydantic import BaseModel, Field

from analytics.models import Figure, Period, VersionMode


class MetricKey(str, Enum):
    """Metrics a question can ask for (spec 4 FR-302; data-model.md MetricKey table)."""

    calls = "calls"
    answered = "answered"
    answer_rate = "answer_rate"
    booking_rate = "booking_rate"
    lead_rate = "lead_rate"
    non_lead_share = "non_lead_share"
    revenue = "revenue"
    revenue_per_call = "revenue_per_call"
    average_booking_value = "average_booking_value"
    average_duration = "average_duration"
    spend = "spend"
    cost_per_call = "cost_per_call"
    cost_per_lead = "cost_per_lead"
    cost_per_booking = "cost_per_booking"
    return_on_spend = "return_on_spend"
    good_share = "good_share"
    ok_share = "ok_share"
    poor_share = "poor_share"
    no_conversation_share = "no_conversation_share"


class GroupKey(str, Enum):
    """How answer rows are grouped (StructuredQuestion.group_by)."""

    none = "none"
    campaign = "campaign"
    channel = "channel"
    location = "location"
    agent = "agent"
    agent_type = "agent_type"
    outcome = "outcome"
    day = "day"
    week = "week"


class SortOrder(str, Enum):
    """Row order for groupings other than day and week (StructuredQuestion.sort)."""

    highest = "highest"
    lowest = "lowest"


class Filters(BaseModel):
    """Optional filters; lists OR within a field, fields AND together (data-model.md Filters)."""

    date_from: dt.date | None = Field(default=None, description="Local call start date, included")
    date_to: dt.date | None = Field(default=None, description="Local call start date, included")
    campaigns: list[str] = Field(default_factory=list,
                                 description='Campaign IDs; "none" = calls with no campaign')
    channels: list[str] = Field(default_factory=list, description="Channel keys")
    locations: list[str] = Field(default_factory=list, description="Location IDs")
    agent_types: list[str] = Field(default_factory=list,
                                   description='"human", "ai" or "unknown" (not in agents file)')
    outcomes: list[str] = Field(default_factory=list,
                                description='Outcome codes; "unknown" = no outcome yet')
    answered: bool | None = Field(default=None, description="Null means both")


class StructuredQuestion(BaseModel):
    """A question in allowed-list form (data-model.md StructuredQuestion)."""

    metric: MetricKey
    group_by: GroupKey = GroupKey.none
    filters: Filters = Field(default_factory=Filters)
    version_mode: VersionMode = VersionMode.latest
    sort: SortOrder = SortOrder.highest
    limit: int | None = Field(default=None, ge=1, le=50, description="Top N rows; null = all")
    notes: list[str] = Field(default_factory=list, max_length=5,
                             description="How vague words were read (FR-308); echoed back")


class DateRange(BaseModel):
    """First and last local call start date of the loaded data."""

    start: dt.date
    end: dt.date


class AnswerRow(BaseModel):
    """One row of an answer (data-model.md AnswerRow)."""

    label: str = Field(description="Display name of the group")
    key: str = Field(description="Matching filter key, for drill-down")
    value: Figure


class QueryAnswer(BaseModel):
    """The computed answer to a structured question (data-model.md QueryAnswer)."""

    question: StructuredQuestion
    reading: str = Field(description="The question in plain words")
    metric_label: str
    metric_kind: str = Field(description="count, percent, money, seconds or ratio")
    denominator_label: str | None = None
    rows: list[AnswerRow]
    has_rows: bool
    empty_message: str | None = None
    data_range: DateRange | None = None
    period: Period | None = Field(default=None, description="Period used for spend metrics")
    notes: list[str] = Field(default_factory=list)


class Option(BaseModel):
    """One choice in a reading-panel dropdown."""

    key: str
    label: str


class MetricOption(Option):
    """One allowed metric with how it is shown and what it is divided by."""

    kind: str
    denominator_label: str | None = None
    description: str


class QuestionGroup(BaseModel):
    """One topic in the Ask page's "Browse questions" list (spec 4 FR-306a)."""

    topic: str
    questions: list[str]


class QueryOptions(BaseModel):
    """Everything the reading panel and the AI reader need (data-model.md QueryOptions)."""

    metrics: list[MetricOption]
    groupings: list[Option]
    campaigns: list[Option]
    channels: list[Option]
    locations: list[Option]
    agents: list[Option]
    agent_types: list[Option]
    outcomes: list[Option]
    data_range: DateRange | None = None
    examples: list[str]
    quick_questions: list[str] = Field(
        description="One-click questions on the Ask page: the examples first, then extras (max 6)")
    question_groups: list[QuestionGroup] = Field(
        description="Ready-made questions by topic for the Browse questions list")
