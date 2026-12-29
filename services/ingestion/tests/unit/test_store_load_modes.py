"""Tests for Replace and Merge loading as one all-or-nothing transaction (T027).

Rules: data-model.md Upload.mode and state transitions; spec FR-003, FR-004, FR-005a.
Owner decision: when a reference file repeats an ID, every row counts as loaded.
"""

import pytest

from conftest import fixture_bytes
from ingestion.models import FileType, Severity, UploadMode
from ingestion.validation import validate_file


def _load(store, name: str, file_type: FileType, mode: UploadMode) -> int:
    """Validate a fixture file and load it.

    Args:
        store: The Store under test.
        name: Fixture file name.
        file_type: Kind of file.
        mode: Merge or replace.

    Returns:
        The upload ID.
    """
    return store.load_upload(file_type, mode, validate_file(fixture_bytes(name), file_type))


def test_merge_adds_every_call_version(store) -> None:
    """All four rows of valid_calls.csv are stored, including both versions of c_3."""
    upload_id = _load(store, "valid_calls.csv", FileType.calls, UploadMode.merge)
    record = store.get_upload(upload_id)
    assert (record.rows_loaded, record.rows_ignored_as_repeats, record.rows_skipped) == (4, 0, 0)
    assert len(store.list_call_versions()) == 4


def test_merge_ignores_exact_repeats_of_stored_rows(store) -> None:
    """Uploading the same calls file twice does not double-count."""
    _load(store, "valid_calls.csv", FileType.calls, UploadMode.merge)
    upload_id = _load(store, "valid_calls.csv", FileType.calls, UploadMode.merge)
    record = store.get_upload(upload_id)
    assert (record.rows_loaded, record.rows_ignored_as_repeats) == (0, 4)
    assert len(store.list_call_versions()) == 4


def test_merge_ignores_exact_repeats_inside_one_file(store) -> None:
    """A second identical row in the same file is ignored as a repeat."""
    upload_id = _load(store, "calls_exact_repeat.csv", FileType.calls, UploadMode.merge)
    record = store.get_upload(upload_id)
    assert (record.rows_loaded, record.rows_ignored_as_repeats) == (1, 1)


def test_replace_clears_calls_first(store) -> None:
    """Replace removes all stored calls before loading the new file."""
    _load(store, "valid_calls.csv", FileType.calls, UploadMode.merge)
    _load(store, "calls_exact_repeat.csv", FileType.calls, UploadMode.replace)
    assert [c.call_id for c in store.list_call_versions()] == ["c_1"]


def test_replace_only_clears_its_own_file_type(store) -> None:
    """Replacing campaigns leaves calls and locations alone."""
    _load(store, "valid_calls.csv", FileType.calls, UploadMode.merge)
    _load(store, "valid_locations.csv", FileType.locations, UploadMode.merge)
    _load(store, "valid_campaigns.csv", FileType.campaigns, UploadMode.replace)
    assert len(store.list_call_versions()) == 4
    assert len(store.list_locations()) == 2


def test_replace_campaigns_removes_old_ids(store) -> None:
    """After a campaigns Replace, only the new file's campaigns exist."""
    _load(store, "valid_campaigns.csv", FileType.campaigns, UploadMode.merge)
    _load(store, "campaigns_duplicate_ids.csv", FileType.campaigns, UploadMode.replace)
    assert [c.campaign_id for c in store.list_campaigns()] == ["cmp_01"]


def test_merge_overwrites_existing_campaigns_and_locations(store) -> None:
    """Merging a campaign or location with an existing ID overwrites it."""
    _load(store, "valid_campaigns.csv", FileType.campaigns, UploadMode.merge)
    _load(store, "campaigns_duplicate_ids.csv", FileType.campaigns, UploadMode.merge)
    names = {c.campaign_id: c.name for c in store.list_campaigns()}
    assert names == {"cmp_01": "New Name", "cmp_02": "Social - Promo"}

    _load(store, "valid_locations.csv", FileType.locations, UploadMode.merge)
    content = b"location_id,name,timezone\nloc_01,Renamed,UTC\n"
    store.load_upload(FileType.locations, UploadMode.merge,
                      validate_file(content, FileType.locations))
    names = {loc.location_id: loc.name for loc in store.list_locations()}
    assert names == {"loc_01": "Renamed", "loc_02": "Bayside Office"}


def test_repeated_reference_ids_all_count_as_loaded(store) -> None:
    """Both rows of a repeated campaign ID count as loaded; one row counts as a warning."""
    upload_id = _load(store, "campaigns_duplicate_ids.csv", FileType.campaigns, UploadMode.merge)
    record = store.get_upload(upload_id)
    assert (record.rows_loaded, record.warnings) == (2, 1)


def test_skipped_rows_and_issues_are_recorded(store) -> None:
    """Skipped rows are counted and every issue is stored with its line number."""
    upload_id = _load(store, "calls_bad_rows.csv", FileType.calls, UploadMode.merge)
    record = store.get_upload(upload_id)
    assert (record.rows_loaded, record.rows_skipped) == (1, 4)
    skipped = [i for i in store.list_issues(upload_id) if i.severity == Severity.skipped]
    assert [i.row_number for i in skipped] == [3, 4, 5, 6]


def test_rows_with_warnings_count_once_each(store) -> None:
    """warnings counts rows loaded with a warning, not individual messages."""
    upload_id = _load(store, "calls_revenue_mismatch.csv", FileType.calls, UploadMode.merge)
    assert store.get_upload(upload_id).warnings == 2


def test_failure_partway_leaves_data_unchanged(store, monkeypatch) -> None:
    """If loading fails partway, stored data and upload history are exactly as before."""
    _load(store, "valid_calls.csv", FileType.calls, UploadMode.merge)
    before = store.list_call_versions()

    def boom(*args, **kwargs):
        """Simulate a failure in the middle of the load."""
        raise RuntimeError("disk full")

    monkeypatch.setattr(store, "insert_call_versions", boom)
    with pytest.raises(RuntimeError):
        _load(store, "calls_exact_repeat.csv", FileType.calls, UploadMode.replace)
    assert store.list_call_versions() == before
    with pytest.raises(KeyError):
        store.get_upload(2)


def test_repeat_rows_carry_no_row_warnings(store) -> None:
    """A row ignored as an exact repeat is not loaded, so its row warnings are not listed (FR-005).

    calls_revenue_mismatch.csv has booked-without-revenue rows that load with a warning the
    first time; merging the same file again loads nothing and must list no warnings.
    """
    first = _load(store, "calls_revenue_mismatch.csv", FileType.calls, UploadMode.merge)
    assert any(i.severity == Severity.warning for i in store.list_issues(first))
    again = _load(store, "calls_revenue_mismatch.csv", FileType.calls, UploadMode.merge)
    record = store.get_upload(again)
    assert record.rows_loaded == 0
    assert [i for i in store.list_issues(again) if i.severity == Severity.warning] == []
