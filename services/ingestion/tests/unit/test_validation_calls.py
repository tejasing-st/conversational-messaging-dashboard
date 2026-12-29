"""Tests for calls row validation (T025).

Rules: data-model.md CallVersion fields, spec FR-007 and FR-007a. Owner decisions: allowed
values match regardless of letter case; a timestamp without a time zone is read as UTC.
"""

from datetime import datetime, timezone

import pytest

from conftest import fixture_bytes
from ingestion.models import Channel, FileType, Outcome, Severity
from ingestion.validation import validate_call_row, validate_file

GOOD = {
    "call_id": "c_1",
    "started_at": "2026-10-12T22:01:06Z",
    "ended_at": "2026-10-12T22:06:20Z",
    "duration_seconds": "314",
    "caller_number_hash": "h_a",
    "tracking_number": "+1-555-0111",
    "campaign_id": "cmp_01",
    "marketing_channel": "paid_search",
    "location_id": "loc_01",
    "answered": "true",
    "outcome": "booked",
    "revenue_usd": "199.00",
    "agent_id": "agt_1",
    "updated_at": "2026-10-12T22:06:37Z",
}


def _row(**changes: str) -> dict[str, str]:
    """Return a valid calls row with some fields changed.

    Args:
        **changes: Field values to override.

    Returns:
        The row as a column-to-text mapping.
    """
    return {**GOOD, **changes}


def test_valid_row_becomes_call_version() -> None:
    """A fully valid row is converted with proper types and no warnings."""
    result = validate_call_row(2, _row())
    assert result.skip_reason is None
    assert result.warnings == []
    call = result.record
    assert call.call_id == "c_1"
    assert call.started_at == datetime(2026, 10, 12, 22, 1, 6, tzinfo=timezone.utc)
    assert call.duration_seconds == 314
    assert call.marketing_channel == Channel.paid_search
    assert call.answered is True
    assert call.outcome == Outcome.booked
    assert call.revenue_usd == 199.0


def test_optional_fields_may_be_empty() -> None:
    """Empty campaign_id, outcome, revenue_usd and agent_id are stored as missing values."""
    result = validate_call_row(2, _row(campaign_id="", outcome="", revenue_usd="", agent_id=""))
    assert result.skip_reason is None
    call = result.record
    assert (call.campaign_id, call.outcome, call.revenue_usd, call.agent_id) == (
        None, None, None, None,
    )


@pytest.mark.parametrize(
    "field",
    ["call_id", "caller_number_hash", "tracking_number", "location_id"],
)
def test_required_text_fields_must_not_be_empty(field) -> None:
    """Required text fields that are empty skip the row and name the field."""
    result = validate_call_row(5, _row(**{field: "  "}))
    assert result.record is None
    assert field in result.skip_reason


@pytest.mark.parametrize("field", ["started_at", "ended_at", "updated_at"])
def test_unreadable_timestamps_skip_the_row(field) -> None:
    """A timestamp that is not ISO 8601 skips the row."""
    result = validate_call_row(3, _row(**{field: "not-a-date"}))
    assert result.record is None
    assert field in result.skip_reason


def test_timestamp_without_time_zone_is_read_as_utc() -> None:
    """A timestamp with no zone is accepted as UTC (owner decision)."""
    result = validate_call_row(2, _row(started_at="2026-10-12T22:01:06"))
    assert result.record.started_at == datetime(2026, 10, 12, 22, 1, 6, tzinfo=timezone.utc)


def test_timestamp_with_offset_is_converted_to_utc() -> None:
    """An offset timestamp is converted to UTC."""
    result = validate_call_row(2, _row(started_at="2026-10-12T18:01:06-04:00"))
    assert result.record.started_at == datetime(2026, 10, 12, 22, 1, 6, tzinfo=timezone.utc)


def test_end_before_start_skips_the_row() -> None:
    """An end time earlier than the start time skips the row."""
    result = validate_call_row(2, _row(ended_at="2026-10-12T22:00:00Z"))
    assert result.record is None
    assert "end time" in result.skip_reason.lower()


@pytest.mark.parametrize("value", ["-5", "3.5", "abc", ""])
def test_duration_must_be_a_whole_number_zero_or_more(value) -> None:
    """Negative, fractional, non-numeric or empty durations skip the row."""
    result = validate_call_row(2, _row(duration_seconds=value))
    assert result.record is None
    assert "duration_seconds" in result.skip_reason


def test_zero_duration_is_valid() -> None:
    """A duration of 0 is allowed."""
    assert validate_call_row(2, _row(duration_seconds="0")).record.duration_seconds == 0


def test_channel_outside_allowed_list_skips_the_row() -> None:
    """An unknown marketing channel skips the row and names the value."""
    result = validate_call_row(2, _row(marketing_channel="tv"))
    assert result.record is None
    assert "tv" in result.skip_reason


def test_outcome_outside_allowed_list_skips_the_row() -> None:
    """An unknown outcome skips the row and names the value."""
    result = validate_call_row(2, _row(outcome="converted"))
    assert result.record is None
    assert "converted" in result.skip_reason


@pytest.mark.parametrize("value", ["maybe", "yes", "1", ""])
def test_answered_must_be_true_or_false(value) -> None:
    """Answered values other than true/false skip the row."""
    result = validate_call_row(2, _row(answered=value))
    assert result.record is None
    assert "answered" in result.skip_reason


def test_allowed_values_match_regardless_of_case() -> None:
    """TRUE, Paid_Search and BOOKED are accepted (owner decision)."""
    result = validate_call_row(
        2, _row(answered="TRUE", marketing_channel="Paid_Search", outcome="BOOKED")
    )
    assert result.record.answered is True
    assert result.record.marketing_channel == Channel.paid_search
    assert result.record.outcome == Outcome.booked


def test_revenue_must_be_a_number_when_present() -> None:
    """Non-numeric revenue skips the row."""
    result = validate_call_row(2, _row(revenue_usd="lots"))
    assert result.record is None
    assert "revenue_usd" in result.skip_reason


def test_several_problems_are_all_listed() -> None:
    """Every problem in a row is listed in one reason."""
    result = validate_call_row(
        2, _row(marketing_channel="tv", answered="maybe", duration_seconds="-1")
    )
    for text in ("tv", "answered", "duration_seconds"):
        assert text in result.skip_reason


def test_booked_without_revenue_loads_with_warning() -> None:
    """A booked call with no revenue is loaded and warned about (FR-007a)."""
    result = validate_call_row(2, _row(outcome="booked", revenue_usd=""))
    assert result.record is not None
    assert len(result.warnings) == 1
    assert "revenue" in result.warnings[0].lower()


def test_non_booked_with_revenue_loads_with_warning() -> None:
    """A non-booked call with revenue is loaded and warned about (FR-007a)."""
    result = validate_call_row(2, _row(outcome="qualified_lead", revenue_usd="50"))
    assert result.record is not None
    assert len(result.warnings) == 1


def test_file_validation_reports_skipped_rows_with_line_numbers() -> None:
    """In calls_bad_rows.csv, line 2 loads and lines 3-6 are skipped with their line numbers."""
    validated = validate_file(fixture_bytes("calls_bad_rows.csv"), FileType.calls)
    assert [number for number, _ in validated.records] == [2]
    skipped = [i for i in validated.issues if i.severity == Severity.skipped]
    assert [i.row_number for i in skipped] == [3, 4, 5, 6]
    assert validated.rows_skipped == 4


def test_file_validation_reports_revenue_warnings() -> None:
    """Both rows of calls_revenue_mismatch.csv load with a warning each."""
    validated = validate_file(fixture_bytes("calls_revenue_mismatch.csv"), FileType.calls)
    assert len(validated.records) == 2
    warnings = [i for i in validated.issues if i.severity == Severity.warning]
    assert [i.row_number for i in warnings] == [2, 3]
