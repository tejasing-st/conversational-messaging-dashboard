"""Merging the same calls file twice changes nothing (T071, spec SC-007, FR-004).

Unchanged dashboard numbers are checked in quickstart scenario #5.
"""

from fastapi.testclient import TestClient

from conftest import fixture_bytes
from ingestion.main import create_app


def _merge_calls(client: TestClient, content: bytes) -> dict:
    """Upload a calls file with Merge and return the summary.

    Args:
        client: The test client.
        content: File bytes.

    Returns:
        The UploadSummary body.
    """
    response = client.post("/uploads/calls", params={"mode": "merge"},
                           files={"file": ("calls.csv", content, "text/csv")})
    assert response.status_code == 200
    return response.json()


def test_second_merge_of_same_file_is_all_repeats(tmp_path) -> None:
    """The second merge loads nothing, ignores every row and leaves stored data unchanged."""
    client = TestClient(create_app(db_path=tmp_path / "t.db"))
    content = fixture_bytes("valid_calls.csv")

    first = _merge_calls(client, content)
    stored_after_first = client.get("/call-versions").json()
    second = _merge_calls(client, content)

    assert first["rows_loaded"] == 4
    assert (second["rows_loaded"], second["rows_ignored_as_repeats"], second["rows_skipped"]) == (
        0, first["rows_loaded"], 0,
    )
    assert client.get("/call-versions").json() == stored_after_first
