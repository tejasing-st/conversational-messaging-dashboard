"""Tests for campaigns and locations row validation (T026).

Rules: data-model.md Campaign and Location fields, spec FR-007b.
"""

import pytest

from conftest import fixture_bytes
from ingestion.models import Channel, FileType, Severity
from ingestion.validation import validate_campaign_row, validate_file, validate_location_row

CAMPAIGN = {"campaign_id": "cmp_01", "name": "Search", "channel": "paid_search",
            "daily_budget_usd": "150.00"}
LOCATION = {"location_id": "loc_01", "name": "Northside", "timezone": "America/New_York"}


def test_valid_campaign_row() -> None:
    """A valid campaigns row becomes a Campaign."""
    result = validate_campaign_row(2, CAMPAIGN)
    assert result.skip_reason is None
    assert result.record.channel == Channel.paid_search
    assert result.record.daily_budget_usd == 150.0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("campaign_id", ""),
        ("name", " "),
        ("channel", "tv"),
        ("daily_budget_usd", "-1"),
        ("daily_budget_usd", "abc"),
        ("daily_budget_usd", ""),
    ],
)
def test_invalid_campaign_rows_are_skipped(field, value) -> None:
    """Empty IDs or names, unknown channels and bad budgets skip the row and name the field."""
    result = validate_campaign_row(4, {**CAMPAIGN, field: value})
    assert result.record is None
    assert field in result.skip_reason


def test_campaign_channel_matches_regardless_of_case() -> None:
    """Channel values are accepted in any letter case."""
    assert validate_campaign_row(2, {**CAMPAIGN, "channel": "SOCIAL"}).record.channel == (
        Channel.social
    )


def test_valid_location_row() -> None:
    """A valid locations row becomes a Location."""
    result = validate_location_row(2, LOCATION)
    assert result.record.timezone == "America/New_York"


@pytest.mark.parametrize(
    ("field", "value"),
    [("location_id", ""), ("name", ""), ("timezone", "Mars/Olympus"), ("timezone", "")],
)
def test_invalid_location_rows_are_skipped(field, value) -> None:
    """Empty fields and time zones that are not IANA names skip the row."""
    result = validate_location_row(3, {**LOCATION, field: value})
    assert result.record is None
    assert field in result.skip_reason


def test_repeated_campaign_id_last_row_wins_with_warning() -> None:
    """Both rows are kept in file order (so the last one is stored) and the repeat is warned."""
    validated = validate_file(fixture_bytes("campaigns_duplicate_ids.csv"), FileType.campaigns)
    assert [(n, c.name) for n, c in validated.records] == [(2, "Old Name"), (3, "New Name")]
    warnings = [i for i in validated.issues if i.severity == Severity.warning]
    assert len(warnings) == 1
    assert warnings[0].row_number == 3
    assert "cmp_01" in warnings[0].reason


def test_repeated_location_id_last_row_wins_with_warning() -> None:
    """A repeated location ID is warned about on the later row."""
    content = b"location_id,name,timezone\nloc_01,A,UTC\nloc_01,B,UTC\n"
    validated = validate_file(content, FileType.locations)
    warnings = [i for i in validated.issues if i.severity == Severity.warning]
    assert [(i.row_number, "loc_01" in i.reason) for i in warnings] == [(3, True)]
