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


class LabeledCount(BaseModel):
    """A count and share for one group (an outcome or a campaign)."""

    label: str
    count: int
    share: float = Field(description="Fraction of total_calls, 0-1")
    denominator: int = Field(description="total_calls the share is computed from (FR-022)")


class DayCount(BaseModel):
    """Calls started on one UTC date."""

    date: dt.date = Field(description="UTC date of started_at")
    count: int


class MetricsSummary(BaseModel):
    """Core dashboard metrics for one version mode (spec FR-012 to FR-017a)."""

    version_mode: VersionMode
    has_data: bool = Field(description="False when no calls are loaded")
    total_calls: int
    answer_rate: NullableNumberWithNote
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
