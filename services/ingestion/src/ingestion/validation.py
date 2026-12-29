"""Checks for uploaded CSV files and their rows.

File-level checks (spec FR-001a, FR-006): the file must be readable text CSV with at least one
data row and every required column. Extra columns are dropped with one warning.

Row-level checks (spec FR-007, FR-007a, FR-007b; data-model.md): each row either becomes a
model (possibly with warnings) or is skipped with a plain-language reason. Line numbers are
spreadsheet line numbers: the header is line 1, the first data row is line 2.

Owner decisions: allowed values match regardless of letter case; a timestamp with no time zone
is read as UTC; a header-only file counts as empty.
"""

import csv
import io
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Generic, TypeVar
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from ingestion.models import (
    Agent,
    AgentType,
    CallVersion,
    Campaign,
    Channel,
    Conversation,
    FileType,
    Location,
    Outcome,
    Severity,
    Step,
    UploadIssue,
)

REQUIRED_COLUMNS: dict[FileType, tuple[str, ...]] = {
    FileType.calls: (
        "call_id", "started_at", "ended_at", "duration_seconds", "caller_number_hash",
        "tracking_number", "campaign_id", "marketing_channel", "location_id", "answered",
        "outcome", "revenue_usd", "agent_id", "updated_at",
    ),
    FileType.campaigns: ("campaign_id", "name", "channel", "daily_budget_usd"),
    FileType.locations: ("location_id", "name", "timezone"),
    FileType.conversations: ("call_id", "steps", "objection_raised", "transcript"),
    FileType.agents: ("agent_id", "name", "type"),
}

EMPTY_FILE_MESSAGE = "This file is empty. Please choose a file with data rows."
NOT_CSV_MESSAGE = "This isn't a CSV file. Please choose a .csv file."

_WHOLE_NUMBER = re.compile(r"^\d+$")
_NEGATIVE_WHOLE_NUMBER = re.compile(r"^-\d+$")
_IANA_ZONES = available_timezones()

ModelT = TypeVar("ModelT", CallVersion, Campaign, Location, Conversation, Agent)
AnyRecord = CallVersion | Campaign | Location | Conversation | Agent
EnumT = TypeVar("EnumT", bound=Enum)


class FileRejected(Exception):
    """The whole file was rejected; nothing from it may be loaded."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        """Create the rejection.

        Args:
            message: Plain-language reason shown to the marketer.
            details: Optional extra data, e.g. {"missing_columns": [...]}.
        """
        super().__init__(message)
        self.message = message
        self.details = details


@dataclass
class ParsedCsv:
    """A CSV file that passed the file-level checks."""

    rows: list[tuple[int, dict[str, str]]]
    """(spreadsheet line number, required-column values) for every non-blank data row."""
    file_issues: list[UploadIssue] = field(default_factory=list)
    """File-level warnings, such as ignored extra columns."""


@dataclass
class RowResult(Generic[ModelT]):
    """The outcome of checking one row."""

    record: ModelT | None = None
    """The converted row, or None when the row is skipped."""
    skip_reason: str | None = None
    """Why the row was skipped, or None when it is valid."""
    warnings: list[str] = field(default_factory=list)
    """Warnings for a row that is still loaded."""


@dataclass
class ValidatedFile:
    """A checked file, ready for the store to load."""

    file_type: FileType
    records: list[tuple[int, AnyRecord]]
    """(line number, model) for every valid row, in file order."""
    issues: list[UploadIssue]
    """File-level warnings, skipped rows and row warnings, in file order."""
    rows_skipped: int
    """Number of rows skipped as invalid."""


# --- file-level checks ------------------------------------------------------------


def _decode(content: bytes) -> str:
    """Decode uploaded bytes as UTF-8 text.

    Args:
        content: Raw file bytes.

    Returns:
        The text, without a leading byte order mark.

    Raises:
        FileRejected: If the bytes are not text.
    """
    if b"\x00" in content:
        raise FileRejected(NOT_CSV_MESSAGE)
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise FileRejected(NOT_CSV_MESSAGE) from error


def parse_csv(content: bytes, file_type: FileType) -> ParsedCsv:
    """Run the file-level checks and split the file into numbered rows.

    Args:
        content: Raw file bytes.
        file_type: Which kind of file this should be.

    Returns:
        The rows (only required columns kept) and any file-level warnings.

    Raises:
        FileRejected: If the file is not a CSV, has no data rows, or lacks required columns.
    """
    text = _decode(content)
    try:
        records = list(csv.reader(io.StringIO(text)))
    except csv.Error as error:
        raise FileRejected(NOT_CSV_MESSAGE) from error

    header_index = next((i for i, rec in enumerate(records) if any(c.strip() for c in rec)), None)
    if header_index is None:
        raise FileRejected(EMPTY_FILE_MESSAGE)
    header = [name.strip() for name in records[header_index]]

    required = REQUIRED_COLUMNS[file_type]
    missing = [name for name in required if name not in header]
    if missing:
        raise FileRejected(
            f"The {file_type.value} file is missing required columns: {', '.join(missing)}.",
            {"missing_columns": missing},
        )

    positions = {name: header.index(name) for name in required}
    rows: list[tuple[int, dict[str, str]]] = []
    for index in range(header_index + 1, len(records)):
        record = records[index]
        if not any(cell.strip() for cell in record):
            continue
        values = {
            name: record[pos].strip() if pos < len(record) else ""
            for name, pos in positions.items()
        }
        rows.append((index + 1, values))
    if not rows:
        raise FileRejected(EMPTY_FILE_MESSAGE)

    file_issues: list[UploadIssue] = []
    extra = [name for name in header if name and name not in required]
    if extra:
        file_issues.append(UploadIssue(
            row_number=None,
            severity=Severity.warning,
            reason=f"These columns are not used and were ignored: {', '.join(extra)}.",
        ))
    return ParsedCsv(rows=rows, file_issues=file_issues)


# --- value helpers ----------------------------------------------------------------

# Plain labels for columns, used in row messages together with the CSV column name so the
# marketer can find the cell (spec FR-020; owner decision "plain label + column").
FIELD_LABELS: dict[str, str] = {
    "call_id": "Call ID",
    "started_at": "Start time",
    "ended_at": "End time",
    "duration_seconds": "Duration",
    "caller_number_hash": "Caller",
    "tracking_number": "Tracking number",
    "campaign_id": "Campaign ID",
    "marketing_channel": "Marketing channel",
    "location_id": "Location ID",
    "answered": "Answered",
    "outcome": "Outcome",
    "revenue_usd": "Revenue",
    "agent_id": "Agent ID",
    "updated_at": "Update time",
    "name": "Name",
    "channel": "Channel",
    "daily_budget_usd": "Daily budget",
    "timezone": "Time zone",
    "steps": "Steps",
    "objection_raised": "Objection raised",
    "transcript": "Transcript",
    "type": "Agent type",
}

# Display names for allowed values (spec FR-020a).
DISPLAY_NAMES: dict[str, str] = {
    "booked": "Booked", "qualified_lead": "Qualified lead", "not_qualified": "Not qualified",
    "missed": "Missed", "voicemail": "Voicemail", "paid_search": "Paid search",
    "social": "Social", "display": "Display", "organic": "Organic", "direct": "Direct",
    "referral": "Referral", "human": "Human", "ai": "AI",
}


def _field(name: str) -> str:
    """Describe a column in plain words plus its CSV column name.

    Args:
        name: CSV column name.

    Returns:
        Text such as "Duration (column duration_seconds)".
    """
    return f"{FIELD_LABELS[name]} (column {name})"


def _stripped(row: dict[str, str]) -> dict[str, str]:
    """Return the row with surrounding spaces removed from every value.

    Args:
        row: The row's values.

    Returns:
        A new mapping with stripped values (missing values become empty text).
    """
    return {name: (value or "").strip() for name, value in row.items()}


def _required_text(row: dict[str, str], name: str, problems: list[str]) -> str:
    """Read a required text value.

    Args:
        row: The row's values.
        name: Column name.
        problems: List to append a problem message to.

    Returns:
        The value (empty if missing).
    """
    value = row[name]
    if not value:
        problems.append(f"{_field(name)} is empty")
    return value


def _timestamp(row: dict[str, str], name: str, problems: list[str]) -> datetime | None:
    """Read an ISO 8601 timestamp as UTC; a value with no time zone is taken as UTC.

    Args:
        row: The row's values.
        name: Column name.
        problems: List to append a problem message to.

    Returns:
        The UTC datetime, or None if unreadable.
    """
    value = row[name]
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        problems.append(f"{_field(name)} '{value}' is not a readable date and time" if value
                        else f"{_field(name)} is empty")
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _choice(row: dict[str, str], name: str, allowed: type[EnumT], problems: list[str],
            *, optional: bool = False) -> EnumT | None:
    """Read a value from a fixed list, ignoring letter case.

    Args:
        row: The row's values.
        name: Column name.
        allowed: Enum of allowed values.
        problems: List to append a problem message to.
        optional: Whether an empty value is allowed.

    Returns:
        The enum member, or None if empty or not allowed.
    """
    value = row[name]
    if not value:
        if not optional:
            problems.append(f"{_field(name)} is empty")
        return None
    try:
        return allowed(value.lower())
    except ValueError:
        options = ", ".join(DISPLAY_NAMES.get(member.value, member.value) for member in allowed)
        problems.append(f"{_field(name)} '{value}' is not allowed (use one of: {options})")
        return None


def _number(row: dict[str, str], name: str, problems: list[str], *, optional: bool = False,
            minimum: float | None = None) -> float | None:
    """Read a decimal number.

    Args:
        row: The row's values.
        name: Column name.
        problems: List to append a problem message to.
        optional: Whether an empty value is allowed.
        minimum: Smallest allowed value, if any.

    Returns:
        The number, or None if empty or invalid.
    """
    value = row[name]
    if not value:
        if not optional:
            problems.append(f"{_field(name)} is empty")
        return None
    try:
        number = float(value)
    except ValueError:
        problems.append(f"{_field(name)} '{value}' is not a number")
        return None
    if not math.isfinite(number):
        problems.append(f"{_field(name)} '{value}' is not a number")
        return None
    if minimum is not None and number < minimum:
        problems.append(f"{_field(name)} must be {minimum:g} or more")
        return None
    return number


def _optional_text(row: dict[str, str], name: str) -> str | None:
    """Read an optional text value.

    Args:
        row: The row's values.
        name: Column name.

    Returns:
        The value, or None if empty.
    """
    return row[name] or None


def _skip(problems: list[str]) -> str:
    """Join row problems into one plain-language reason.

    Args:
        problems: Individual problem messages.

    Returns:
        A single sentence listing every problem.
    """
    return "Row not loaded: " + "; ".join(problems) + "."


# --- row checks -------------------------------------------------------------------


def validate_call_row(row_number: int, row: dict[str, str]) -> RowResult[CallVersion]:
    """Check one calls row (data-model.md CallVersion, spec FR-007, FR-007a).

    Args:
        row_number: Spreadsheet line number of the row.
        row: Values of the required columns.

    Returns:
        The CallVersion with any warnings, or a skip reason listing every problem.
    """
    row = _stripped(row)
    problems: list[str] = []
    call_id = _required_text(row, "call_id", problems)
    started_at = _timestamp(row, "started_at", problems)
    ended_at = _timestamp(row, "ended_at", problems)

    duration_text = row["duration_seconds"]
    duration: int | None = None
    if _WHOLE_NUMBER.match(duration_text):
        duration = int(duration_text)
    elif _NEGATIVE_WHOLE_NUMBER.match(duration_text):
        problems.append(f"{_field('duration_seconds')} must be zero or more")
    elif not duration_text:
        problems.append(f"{_field('duration_seconds')} is empty")
    else:
        problems.append(f"{_field('duration_seconds')} '{duration_text}' is not a whole number")

    caller = _required_text(row, "caller_number_hash", problems)
    tracking = _required_text(row, "tracking_number", problems)
    channel = _choice(row, "marketing_channel", Channel, problems)
    location_id = _required_text(row, "location_id", problems)

    answered_text = row["answered"].lower()
    answered: bool | None = None
    if answered_text in ("true", "false"):
        answered = answered_text == "true"
    else:
        problems.append(f"{_field('answered')} must be true or false (found '{row['answered']}')")

    outcome = _choice(row, "outcome", Outcome, problems, optional=True)
    revenue = _number(row, "revenue_usd", problems, optional=True)
    updated_at = _timestamp(row, "updated_at", problems)

    if started_at and ended_at and ended_at < started_at:
        problems.append("the end time is before the start time")
    if problems:
        return RowResult(skip_reason=_skip(problems))

    warnings: list[str] = []
    if outcome == Outcome.booked and revenue is None:
        warnings.append("This booked call has no revenue; it was loaded with no revenue.")
    elif outcome != Outcome.booked and revenue is not None:
        warnings.append("This call has revenue but is not marked as booked; it was loaded as is.")

    record = CallVersion(
        call_id=call_id, started_at=started_at, ended_at=ended_at, duration_seconds=duration,
        caller_number_hash=caller, tracking_number=tracking,
        campaign_id=_optional_text(row, "campaign_id"), marketing_channel=channel,
        location_id=location_id, answered=answered, outcome=outcome, revenue_usd=revenue,
        agent_id=_optional_text(row, "agent_id"), updated_at=updated_at,
    )
    return RowResult(record=record, warnings=warnings)


def validate_campaign_row(row_number: int, row: dict[str, str]) -> RowResult[Campaign]:
    """Check one campaigns row (data-model.md Campaign).

    Args:
        row_number: Spreadsheet line number of the row.
        row: Values of the required columns.

    Returns:
        The Campaign, or a skip reason listing every problem.
    """
    row = _stripped(row)
    problems: list[str] = []
    campaign_id = _required_text(row, "campaign_id", problems)
    name = _required_text(row, "name", problems)
    channel = _choice(row, "channel", Channel, problems)
    budget = _number(row, "daily_budget_usd", problems, minimum=0)
    if problems:
        return RowResult(skip_reason=_skip(problems))
    return RowResult(record=Campaign(
        campaign_id=campaign_id, name=name, channel=channel, daily_budget_usd=budget,
    ))


def validate_location_row(row_number: int, row: dict[str, str]) -> RowResult[Location]:
    """Check one locations row (data-model.md Location).

    Args:
        row_number: Spreadsheet line number of the row.
        row: Values of the required columns.

    Returns:
        The Location, or a skip reason listing every problem.
    """
    row = _stripped(row)
    problems: list[str] = []
    location_id = _required_text(row, "location_id", problems)
    name = _required_text(row, "name", problems)
    zone = row["timezone"]
    if not zone:
        problems.append(f"{_field('timezone')} is empty")
    elif not _is_iana_zone(zone):
        problems.append(f"{_field('timezone')} '{zone}' is not a recognised time zone name")
    if problems:
        return RowResult(skip_reason=_skip(problems))
    return RowResult(record=Location(location_id=location_id, name=name, timezone=zone))


def validate_conversation_row(row_number: int, row: dict[str, str]) -> RowResult[Conversation]:
    """Check one conversations row (spec 3 data-model.md Conversation, FR-201, FR-202).

    Steps are split on "|" and matched regardless of letter case; spaces around each step
    are ignored. The transcript is kept as written and may be empty.

    Args:
        row_number: Spreadsheet line number of the row.
        row: Values of the required columns.

    Returns:
        The Conversation, or a skip reason listing every problem.
    """
    row = _stripped(row)
    problems: list[str] = []
    call_id = _required_text(row, "call_id", problems)

    steps: list[Step] = []
    steps_text = row["steps"]
    if not steps_text:
        problems.append(f"{_field('steps')} is empty")
    else:
        unknown: list[str] = []
        for part in steps_text.split("|"):
            name = part.strip()
            try:
                steps.append(Step(name.lower()))
            except ValueError:
                unknown.append(name or "(blank)")
        if unknown:
            allowed = ", ".join(step.value for step in Step)
            problems.append(
                f"{_field('steps')} has steps that are not allowed: {', '.join(unknown)} "
                f"(use: {allowed}, separated by |)"
            )

    flag_text = row["objection_raised"].lower()
    objection: bool | None = None
    if flag_text in ("true", "false"):
        objection = flag_text == "true"
    else:
        problems.append(
            f"{_field('objection_raised')} must be true or false "
            f"(found '{row['objection_raised']}')"
        )
    if problems:
        return RowResult(skip_reason=_skip(problems))
    return RowResult(record=Conversation(
        call_id=call_id, steps=steps, objection_raised=objection, transcript=row["transcript"],
    ))


def validate_agent_row(row_number: int, row: dict[str, str]) -> RowResult[Agent]:
    """Check one agents row (spec 3 data-model.md Agent, FR-203).

    Args:
        row_number: Spreadsheet line number of the row.
        row: Values of the required columns.

    Returns:
        The Agent, or a skip reason listing every problem.
    """
    row = _stripped(row)
    problems: list[str] = []
    agent_id = _required_text(row, "agent_id", problems)
    agent_type = _choice(row, "type", AgentType, problems)
    if problems:
        return RowResult(skip_reason=_skip(problems))
    return RowResult(record=Agent(
        agent_id=agent_id, name=_optional_text(row, "name"), type=agent_type,
    ))


def _is_iana_zone(name: str) -> bool:
    """Check that a name is a valid IANA time zone.

    Args:
        name: Candidate zone name, e.g. "America/New_York".

    Returns:
        True if the zone exists.
    """
    if name in _IANA_ZONES:
        return True
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


_ROW_CHECKS = {
    FileType.calls: validate_call_row,
    FileType.campaigns: validate_campaign_row,
    FileType.locations: validate_location_row,
    FileType.conversations: validate_conversation_row,
    FileType.agents: validate_agent_row,
}
_ID_FIELD = {
    FileType.campaigns: "campaign_id",
    FileType.locations: "location_id",
    FileType.conversations: "call_id",
    FileType.agents: "agent_id",
}
_ID_LABEL = {
    FileType.campaigns: "Campaign ID",
    FileType.locations: "Location ID",
    FileType.conversations: "Call ID",
    FileType.agents: "Agent ID",
}


def validate_file(content: bytes, file_type: FileType) -> ValidatedFile:
    """Run every file and row check for an upload.

    For campaigns, locations, conversations and agents, a repeated ID keeps every row in file
    order (so the last one is stored) and warns on each later row (FR-007b).

    Args:
        content: Raw file bytes.
        file_type: Kind of file.

    Returns:
        Valid records with their line numbers, all issues, and the skipped-row count.

    Raises:
        FileRejected: If the file fails a file-level check.
    """
    parsed = parse_csv(content, file_type)
    check = _ROW_CHECKS[file_type]
    records: list[tuple[int, AnyRecord]] = []
    issues = list(parsed.file_issues)
    skipped = 0
    first_line_by_id: dict[str, int] = {}

    for row_number, row in parsed.rows:
        result = check(row_number, row)
        if result.record is None:
            skipped += 1
            issues.append(UploadIssue(
                row_number=row_number, severity=Severity.skipped, reason=result.skip_reason,
            ))
            continue
        records.append((row_number, result.record))
        warnings = list(result.warnings)
        if file_type in _ID_FIELD:
            record_id = getattr(result.record, _ID_FIELD[file_type])
            if record_id in first_line_by_id:
                warnings.append(
                    f"{_ID_LABEL[file_type]} '{record_id}' also appears on line "
                    f"{first_line_by_id[record_id]}; this later row was used."
                )
            else:
                first_line_by_id[record_id] = row_number
        issues.extend(
            UploadIssue(row_number=row_number, severity=Severity.warning, reason=text)
            for text in warnings
        )
    return ValidatedFile(file_type=file_type, records=records, issues=issues,
                         rows_skipped=skipped)
