"""Contract tests for POST /uploads/{file_type}?mode= (T029).

Shapes follow contracts/ingestion.openapi.yaml (UploadSummary and Problem).
"""

import pytest
from fastapi.testclient import TestClient

from conftest import fixture_bytes
from ingestion.main import create_app

SUMMARY_KEYS = {
    "upload_id", "file_type", "mode", "uploaded_at", "rows_loaded", "rows_ignored_as_repeats",
    "rows_skipped", "warnings", "issues_total", "issues",
}


@pytest.fixture
def client(tmp_path) -> TestClient:
    """Provide a test client backed by an empty temporary database."""
    return TestClient(create_app(db_path=tmp_path / "t.db"))


def _upload(client: TestClient, file_type: str, mode: str, content: bytes,
            filename: str = "data.csv"):
    """POST a file to the upload endpoint.

    Args:
        client: The test client.
        file_type: Path parameter value.
        mode: Query parameter value.
        content: File bytes.
        filename: Name sent with the file.

    Returns:
        The HTTP response.
    """
    return client.post(
        f"/uploads/{file_type}",
        params={"mode": mode},
        files={"file": (filename, content, "text/csv")},
    )


def test_successful_upload_returns_summary(client) -> None:
    """A valid calls file returns 200 with every UploadSummary field."""
    response = _upload(client, "calls", "merge", fixture_bytes("valid_calls.csv"))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == SUMMARY_KEYS
    assert body["file_type"] == "calls"
    assert body["mode"] == "merge"
    assert body["uploaded_at"].endswith("Z")
    assert (body["rows_loaded"], body["rows_ignored_as_repeats"], body["rows_skipped"]) == (4, 0, 0)
    assert body["issues_total"] == len(body["issues"])


def test_summary_lists_issues_with_line_numbers(client) -> None:
    """Skipped rows appear as issues with row_number, severity and reason."""
    body = _upload(client, "calls", "merge", fixture_bytes("calls_bad_rows.csv")).json()
    skipped = [i for i in body["issues"] if i["severity"] == "skipped"]
    assert [i["row_number"] for i in skipped] == [3, 4, 5, 6]
    assert all(i["reason"] for i in skipped)
    assert body["rows_skipped"] == 4


def test_extra_column_warning_has_no_row_number(client) -> None:
    """The extra-columns warning is file-level, so row_number is null."""
    body = _upload(client, "calls", "merge", fixture_bytes("calls_extra_column.csv")).json()
    file_level = [i for i in body["issues"] if i["row_number"] is None]
    assert len(file_level) == 1 and "notes" in file_level[0]["reason"]


def test_issues_are_capped_at_first_100(client) -> None:
    """Only the first 100 issues are returned; issues_total counts all of them."""
    header = "location_id,name,timezone\n"
    rows = "".join(f"loc_{n},Name,Not/AZone\n" for n in range(150))
    body = _upload(client, "locations", "merge", (header + rows).encode()).json()
    assert body["issues_total"] == 150
    assert len(body["issues"]) == 100
    assert body["issues"][0]["row_number"] == 2
    assert body["issues"][-1]["row_number"] == 101


def test_missing_columns_returns_422_problem(client) -> None:
    """Missing required columns give 422 with details.missing_columns."""
    response = _upload(client, "calls", "merge", fixture_bytes("calls_missing_columns.csv"))
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"message", "details"}
    assert "outcome" in body["details"]["missing_columns"]


@pytest.mark.parametrize(
    ("content", "filename"),
    [(b"", "empty.csv"), (b"location_id,name,timezone\n", "header.csv")],
)
def test_empty_file_returns_422(client, content, filename) -> None:
    """Empty and header-only files are rejected whole and nothing is stored."""
    response = _upload(client, "locations", "replace", content, filename)
    assert response.status_code == 422
    assert response.json()["message"] == "This file is empty. Please choose a file with data rows."
    assert client.get("/locations").json() == []


def test_non_csv_file_returns_422(client) -> None:
    """A binary file is rejected whole with a plain message."""
    response = _upload(client, "calls", "merge", fixture_bytes("not_csv.png"), "photo.png")
    assert response.status_code == 422
    assert response.json()["message"] == "This isn't a CSV file. Please choose a .csv file."


def test_rejected_replace_keeps_existing_data(client) -> None:
    """A rejected Replace upload does not clear the stored data."""
    _upload(client, "locations", "merge", fixture_bytes("valid_locations.csv"))
    _upload(client, "locations", "replace", b"")
    assert len(client.get("/locations").json()) == 2


@pytest.mark.parametrize(
    ("file_type", "mode"),
    [("agents", "merge"), ("calls", "append"), ("calls", "")],
)
def test_invalid_file_type_or_mode_returns_422(client, file_type, mode) -> None:
    """Unknown file types or modes give a 422 Problem."""
    response = _upload(client, file_type, mode, fixture_bytes("valid_calls.csv"))
    assert response.status_code == 422
    assert set(response.json()) == {"message", "details"}


def test_missing_file_returns_422(client) -> None:
    """A request without a file part gives a 422 Problem."""
    response = client.post("/uploads/calls", params={"mode": "merge"})
    assert response.status_code == 422
    assert "message" in response.json()
