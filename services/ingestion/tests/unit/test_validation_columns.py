"""Tests for file-level checks: required columns, empty and non-CSV files, extra columns (T024).

Rules: spec FR-001a and FR-006.
"""

import pytest

from conftest import fixture_bytes
from ingestion.models import FileType, Severity
from ingestion.validation import REQUIRED_COLUMNS, FileRejected, parse_csv


def test_required_columns_per_file_type() -> None:
    """Required columns match spec FR-001a exactly."""
    assert REQUIRED_COLUMNS[FileType.calls] == (
        "call_id", "started_at", "ended_at", "duration_seconds", "caller_number_hash",
        "tracking_number", "campaign_id", "marketing_channel", "location_id", "answered",
        "outcome", "revenue_usd", "agent_id", "updated_at",
    )
    assert REQUIRED_COLUMNS[FileType.campaigns] == (
        "campaign_id", "name", "channel", "daily_budget_usd",
    )
    assert REQUIRED_COLUMNS[FileType.locations] == ("location_id", "name", "timezone")


@pytest.mark.parametrize(
    ("name", "file_type"),
    [
        ("valid_calls.csv", FileType.calls),
        ("valid_campaigns.csv", FileType.campaigns),
        ("valid_locations.csv", FileType.locations),
    ],
)
def test_valid_files_parse_with_spreadsheet_line_numbers(name, file_type) -> None:
    """Data rows are numbered from line 2 (the header is line 1)."""
    parsed = parse_csv(fixture_bytes(name), file_type)
    assert [number for number, _ in parsed.rows][0] == 2
    assert parsed.file_issues == []


def test_missing_columns_are_named() -> None:
    """A file missing required columns is rejected and the missing columns are listed."""
    with pytest.raises(FileRejected) as caught:
        parse_csv(fixture_bytes("calls_missing_columns.csv"), FileType.calls)
    missing = caught.value.details["missing_columns"]
    assert missing == [
        "ended_at", "duration_seconds", "caller_number_hash", "tracking_number", "campaign_id",
        "marketing_channel", "location_id", "answered", "outcome", "revenue_usd", "agent_id",
        "updated_at",
    ]
    assert "missing" in caught.value.message.lower()
    assert "ended_at" in caught.value.message


def test_wrong_file_type_is_reported_as_missing_columns() -> None:
    """Uploading a locations file as campaigns names the campaign columns it lacks."""
    with pytest.raises(FileRejected) as caught:
        parse_csv(fixture_bytes("valid_locations.csv"), FileType.campaigns)
    assert caught.value.details["missing_columns"] == ["campaign_id", "channel", "daily_budget_usd"]


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"   \n\n",
        b"location_id,name,timezone\n",
        b"location_id,name,timezone\n\n\n",
    ],
    ids=["no-bytes", "whitespace", "header-only", "header-and-blank-lines"],
)
def test_empty_file_is_rejected(content) -> None:
    """A file with no data rows is rejected whole as empty."""
    with pytest.raises(FileRejected) as caught:
        parse_csv(content, FileType.locations)
    assert caught.value.message == "This file is empty. Please choose a file with data rows."


def test_non_csv_file_is_rejected() -> None:
    """A binary file (an image) is rejected whole as not a CSV."""
    with pytest.raises(FileRejected) as caught:
        parse_csv(fixture_bytes("not_csv.png"), FileType.calls)
    assert caught.value.message == "This isn't a CSV file. Please choose a .csv file."


def test_extra_columns_are_ignored_with_one_warning() -> None:
    """Unknown columns are dropped from rows and named in one file-level warning."""
    parsed = parse_csv(fixture_bytes("calls_extra_column.csv"), FileType.calls)
    assert "notes" not in parsed.rows[0][1]
    assert len(parsed.file_issues) == 1
    issue = parsed.file_issues[0]
    assert issue.row_number is None
    assert issue.severity == Severity.warning
    assert "notes" in issue.reason


def test_header_whitespace_and_byte_order_mark_are_tolerated() -> None:
    """A UTF-8 byte order mark and spaces around header names do not break column checks."""
    content = "\ufefflocation_id , name,timezone\nloc_01,North,America/New_York\n".encode()
    parsed = parse_csv(content, FileType.locations)
    assert parsed.rows == [(2, {"location_id": "loc_01", "name": "North",
                                "timezone": "America/New_York"})]


def test_blank_lines_keep_spreadsheet_numbering() -> None:
    """A blank line still counts as a spreadsheet line, so later rows keep their numbers."""
    content = b"location_id,name,timezone\nloc_01,A,UTC\n\nloc_02,B,UTC\n"
    parsed = parse_csv(content, FileType.locations)
    assert [number for number, _ in parsed.rows] == [2, 4]
