"""Tests for unknown campaign and location warnings (T028).

Rules: spec FR-010, FR-010a. A campaign_id or location_id not found in the currently loaded
campaigns or locations is stored as-is and reported as a warning.
"""

from conftest import fixture_bytes
from ingestion.models import FileType, Severity, UploadMode
from ingestion.validation import validate_file


def _load(store, name: str, file_type: FileType) -> int:
    """Validate and merge a fixture file.

    Args:
        store: The Store under test.
        name: Fixture file name.
        file_type: Kind of file.

    Returns:
        The upload ID.
    """
    return store.load_upload(
        file_type, UploadMode.merge, validate_file(fixture_bytes(name), file_type)
    )


def _warnings(store, upload_id: int) -> list:
    """Return the warning issues of an upload.

    Args:
        store: The Store under test.
        upload_id: The upload ID.

    Returns:
        Warning issues in the order recorded.
    """
    return [i for i in store.list_issues(upload_id) if i.severity == Severity.warning]


def test_unknown_campaign_and_location_are_stored_and_warned(store) -> None:
    """cmp_99 and loc_99 are not loaded: the call is stored with one warning for each."""
    _load(store, "valid_campaigns.csv", FileType.campaigns)
    _load(store, "valid_locations.csv", FileType.locations)
    upload_id = _load(store, "calls_unknown_refs.csv", FileType.calls)

    assert [c.call_id for c in store.list_call_versions()] == ["c_8"]
    warnings = _warnings(store, upload_id)
    assert [i.row_number for i in warnings] == [2, 2]
    assert "cmp_99" in warnings[0].reason and "Unknown campaign" in warnings[0].reason
    assert "loc_99" in warnings[1].reason and "Unknown location" in warnings[1].reason
    record = store.get_upload(upload_id)
    assert (record.rows_loaded, record.warnings) == (1, 1)


def test_known_references_and_empty_campaign_are_not_warned(store) -> None:
    """Loaded IDs raise no warning, and an empty campaign_id means "No campaign", not unknown."""
    _load(store, "valid_campaigns.csv", FileType.campaigns)
    _load(store, "valid_locations.csv", FileType.locations)
    upload_id = _load(store, "valid_calls.csv", FileType.calls)
    assert _warnings(store, upload_id) == []


def test_calls_loaded_before_reference_data_are_warned(store) -> None:
    """With no campaigns or locations loaded yet, every given ID is reported as unknown."""
    upload_id = _load(store, "valid_calls.csv", FileType.calls)
    reasons = [i.reason for i in _warnings(store, upload_id)]
    # 4 rows: 2 with cmp_01 (c_3 has no campaign), all 4 with a location ID.
    assert sum("Unknown campaign" in r for r in reasons) == 2
    assert sum("Unknown location" in r for r in reasons) == 4


def test_repeats_are_not_warned_twice(store) -> None:
    """Rows ignored as exact repeats raise no unknown-reference warnings."""
    _load(store, "calls_unknown_refs.csv", FileType.calls)
    upload_id = _load(store, "calls_unknown_refs.csv", FileType.calls)
    assert _warnings(store, upload_id) == []
