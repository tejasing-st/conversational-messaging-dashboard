"""Pydantic models for the Ingestion service.

Fields and allowed values follow specs/001-call-data-dashboard/data-model.md and the
schemas in contracts/ingestion.openapi.yaml; conversations and agents follow
specs/003-agent-analysis-scoring/data-model.md.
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
    conversations = "conversations"
    agents = "agents"


class Step(str, Enum):
    """Allowed conversation steps, in display order (spec 3 FR-202; Conversation.steps)."""

    greeting = "greeting"
    identify_need = "identify_need"
    qualify = "qualify"
    quote_price = "quote_price"
    handle_objection = "handle_objection"
    confirm_details = "confirm_details"
    offer_booking = "offer_booking"
    wrap_up = "wrap_up"


class AgentType(str, Enum):
    """Allowed agent types (spec 3 FR-203; Agent.type)."""

    human = "human"
    ai = "ai"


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


class Conversation(BaseModel):
    """One row of conversations.csv; identified by call_id (spec 3 data-model.md)."""

    call_id: str
    steps: list[Step] = Field(min_length=1, description="Conversation steps in order")
    objection_raised: bool = Field(description="Whether the caller raised an objection")
    transcript: str = Field(default="", description="Short transcript; may be empty")


class Agent(BaseModel):
    """One row of agents.csv; identified by agent_id (spec 3 data-model.md)."""

    agent_id: str
    name: str | None = Field(default=None, description="Display name; None shows the agent_id")
    type: AgentType


class UploadIssue(BaseModel):
    """A skipped row or a warning attached to an upload."""

    row_number: int | None = Field(
        default=None,
        description="Spreadsheet line number (header is line 1); None for file-level warnings.",
    )
    severity: Severity
    reason: str


class DataState(BaseModel):
    """The latest finished upload; changes on every upload (spec 4 data-model.md DataState).

    The AI service keys saved readings and takeaways by upload_id (spec 4 research R5).
    """

    upload_id: int | None = Field(description="Latest finished upload; null before any upload")
    uploaded_at: datetime | None = Field(description="When that upload finished")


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
