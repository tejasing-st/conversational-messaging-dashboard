"""Pydantic models for the Ingestion service.

Fields and allowed values follow specs/001-call-data-dashboard/data-model.md and the
schemas in contracts/ingestion.openapi.yaml.
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_serializer


class Channel(str, Enum):
    """Allowed marketing channels (CallVersion.marketing_channel, Campaign.channel)."""

    paid_search = "paid_search"
    social = "social"
    display = "display"
    organic = "organic"
    direct = "direct"
    referral = "referral"


class Outcome(str, Enum):
    """Allowed call outcomes (CallVersion.outcome); an empty outcome is stored as None."""

    booked = "booked"
    qualified_lead = "qualified_lead"
    not_qualified = "not_qualified"
    missed = "missed"
    voicemail = "voicemail"


class FileType(str, Enum):
    """Kinds of CSV file that can be uploaded (Upload.file_type)."""

    calls = "calls"
    campaigns = "campaigns"
    locations = "locations"


class UploadMode(str, Enum):
    """How an upload combines with existing data (Upload.mode)."""

    merge = "merge"
    replace = "replace"


class Severity(str, Enum):
    """Kind of upload issue (UploadIssue.severity)."""

    skipped = "skipped"
    warning = "warning"


def _iso_z(value: datetime) -> str:
    """Format a UTC datetime as ISO 8601 with a trailing 'Z'.

    Args:
        value: A timezone-aware UTC datetime.

    Returns:
        The timestamp text, for example "2026-10-12T22:01:06Z".
    """
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


class CallVersion(BaseModel):
    """One row of calls.csv; identified by (call_id, updated_at)."""

    call_id: str
    started_at: datetime
    ended_at: datetime
    duration_seconds: int = Field(ge=0)
    caller_number_hash: str
    tracking_number: str
    campaign_id: str | None = None
    marketing_channel: Channel
    location_id: str
    answered: bool
    outcome: Outcome | None = None
    revenue_usd: float | None = None
    agent_id: str | None = None
    updated_at: datetime

    @field_serializer("started_at", "ended_at", "updated_at")
    def _serialize_timestamp(self, value: datetime) -> str:
        """Serialize timestamps as ISO 8601 UTC text ending in 'Z'.

        Args:
            value: The timestamp to serialize.

        Returns:
            The formatted timestamp.
        """
        return _iso_z(value)


class Campaign(BaseModel):
    """One row of campaigns.csv; identified by campaign_id."""

    campaign_id: str
    name: str
    channel: Channel
    daily_budget_usd: float = Field(ge=0)


class Location(BaseModel):
    """One row of locations.csv; identified by location_id."""

    location_id: str
    name: str
    timezone: str


class UploadIssue(BaseModel):
    """A skipped row or a warning attached to an upload."""

    row_number: int | None = Field(
        default=None,
        description="Spreadsheet line number (header is line 1); None for file-level warnings.",
    )
    severity: Severity
    reason: str


class UploadRecord(BaseModel):
    """Stored counts for one upload (data-model.md Upload)."""

    upload_id: int
    file_type: FileType
    mode: UploadMode
    uploaded_at: datetime
    rows_loaded: int = 0
    rows_ignored_as_repeats: int = 0
    rows_skipped: int = 0
    warnings: int = 0


class UploadSummary(UploadRecord):
    """Response for an upload: counts plus the first 100 issues (FR-005)."""

    issues_total: int
    issues: list[UploadIssue]

    @field_serializer("uploaded_at")
    def _serialize_uploaded_at(self, value: datetime) -> str:
        """Serialize the upload time as ISO 8601 UTC text ending in 'Z'.

        Args:
            value: The upload timestamp.

        Returns:
            The formatted timestamp.
        """
        return _iso_z(value)


class Problem(BaseModel):
    """Shared error shape for all services."""

    message: str
    details: dict[str, Any] | None = None
