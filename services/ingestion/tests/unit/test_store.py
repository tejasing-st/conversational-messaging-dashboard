"""Tests for the SQLite store schema and basic reads/writes (task T009).

Covers data-model.md entities CallVersion, Campaign, Location, Upload and UploadIssue.
"""

from datetime import datetime, timezone

import pytest

from ingestion.models import (
    CallVersion,
    Campaign,
    Channel,
    FileType,
    Location,
    Outcome,
    Severity,
    UploadMode,
)
from ingestion.store import Store


def _call(call_id: str = "c_1", updated: str = "2026-10-12T22:06:37Z", **overrides) -> CallVersion:
    """Build a valid CallVersion for tests, with optional field overrides."""
    data = {
        "call_id": call_id,
        "started_at": "2026-10-12T22:01:06Z",
        "ended_at": "2026-10-12T22:06:20Z",
        "duration_seconds": 314,
        "caller_number_hash": "h_a",
        "tracking_number": "+1-555-0111",
        "campaign_id": "cmp_01",
        "marketing_channel": Channel.paid_search,
        "location_id": "loc_01",
        "answered": True,
        "outcome": Outcome.booked,
        "revenue_usd": 199.0,
        "agent_id": "agt_1",
        "updated_at": updated,
    }
    data.update(overrides)
    return CallVersion(**data)


@pytest.fixture
def store(tmp_path) -> Store:
    """Provide a fresh store backed by a temporary SQLite file."""
    return Store(tmp_path / "test.db")


def test_new_store_is_empty(store: Store) -> None:
    """A new database has no call versions, campaigns or locations."""
    assert store.list_call_versions() == []
    assert store.list_campaigns() == []
    assert store.list_locations() == []


def test_call_versions_round_trip_with_nullable_fields(store: Store) -> None:
    """Call versions are stored and read back unchanged, including empty optional fields."""
    first = _call()
    second = _call(
        "c_2",
        campaign_id=None,
        outcome=None,
        revenue_usd=None,
        agent_id=None,
        answered=False,
    )
    with store.transaction() as conn:
        store.insert_call_versions(conn, [first, second])

    stored = store.list_call_versions()
    assert stored == [first, second]
    assert stored[0].started_at == datetime(2026, 10, 12, 22, 1, 6, tzinfo=timezone.utc)


def test_call_version_identity_is_call_id_plus_updated_at(store: Store) -> None:
    """Two versions of the same call with different update times are both kept."""
    v1 = _call(updated="2026-10-12T22:06:37Z", outcome=None)
    v2 = _call(updated="2026-10-14T10:00:00Z")
    with store.transaction() as conn:
        store.insert_call_versions(conn, [v1, v2])
    assert len(store.list_call_versions()) == 2
    with store.transaction() as conn:
        assert store.call_version_exists(conn, "c_1", v2.updated_at)


def test_campaigns_and_locations_round_trip(store: Store) -> None:
    """Campaigns and locations are stored by ID and read back."""
    campaign = Campaign(
        campaign_id="cmp_01", name="Search", channel=Channel.paid_search, daily_budget_usd=150.0
    )
    location = Location(location_id="loc_01", name="Northside", timezone="America/New_York")
    with store.transaction() as conn:
        store.upsert_campaigns(conn, [campaign])
        store.upsert_locations(conn, [location])
    assert store.list_campaigns() == [campaign]
    assert store.list_locations() == [location]


def test_upload_and_issues_are_recorded(store: Store) -> None:
    """An upload record and its issues are stored and linked by upload ID."""
    with store.transaction() as conn:
        upload_id = store.create_upload(conn, FileType.calls, UploadMode.merge)
        store.add_issue(conn, upload_id, 3, Severity.skipped, "Outcome 'converted' is not allowed.")
        store.add_issue(conn, upload_id, None, Severity.warning, "Column 'notes' was ignored.")
        store.finish_upload(conn, upload_id, rows_loaded=5, rows_ignored_as_repeats=1,
                            rows_skipped=1, warnings=1)

    upload = store.get_upload(upload_id)
    assert upload.file_type == FileType.calls
    assert upload.mode == UploadMode.merge
    assert (upload.rows_loaded, upload.rows_ignored_as_repeats, upload.rows_skipped,
            upload.warnings) == (5, 1, 1, 1)
    issues = store.list_issues(upload_id)
    assert [i.row_number for i in issues] == [3, None]
    assert issues[0].severity == Severity.skipped


def test_transaction_rolls_back_on_error(store: Store) -> None:
    """If anything fails inside a transaction, nothing from it is kept (FR-005a)."""
    with pytest.raises(RuntimeError):
        with store.transaction() as conn:
            store.insert_call_versions(conn, [_call()])
            raise RuntimeError("boom")
    assert store.list_call_versions() == []
