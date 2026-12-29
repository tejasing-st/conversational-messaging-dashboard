"""Tests for the gateway upload route POST /api/uploads/{file_type} (T030)."""

import httpx
import respx
from fastapi.testclient import TestClient

from gateway.main import create_app

INGESTION = "http://ingestion.test"
ANALYTICS = "http://analytics.test"


def _client() -> TestClient:
    """Build a gateway client pointing at fake backends."""
    return TestClient(create_app(ingestion_url=INGESTION, analytics_url=ANALYTICS))


@respx.mock
def test_upload_is_forwarded_to_ingestion() -> None:
    """The multipart file and mode reach Ingestion; its summary comes back unchanged."""
    summary = {"upload_id": 1, "rows_loaded": 4}
    route = respx.post(f"{INGESTION}/uploads/calls").mock(
        return_value=httpx.Response(200, json=summary)
    )
    response = _client().post(
        "/api/uploads/calls",
        params={"mode": "merge"},
        files={"file": ("calls.csv", b"call_id\nc_1\n", "text/csv")},
    )
    assert response.status_code == 200
    assert response.json() == summary
    sent = route.calls.last.request
    assert sent.url.params["mode"] == "merge"
    assert b"c_1" in sent.content
    assert sent.headers["content-type"].startswith("multipart/form-data")


@respx.mock
def test_upload_problem_passes_through() -> None:
    """An Ingestion 422 Problem reaches the UI unchanged."""
    problem = {"message": "This file is empty. Please choose a file with data rows.",
               "details": None}
    respx.post(f"{INGESTION}/uploads/locations").mock(
        return_value=httpx.Response(422, json=problem)
    )
    response = _client().post(
        "/api/uploads/locations", params={"mode": "replace"},
        files={"file": ("l.csv", b"", "text/csv")},
    )
    assert response.status_code == 422
    assert response.json() == problem


@respx.mock
def test_upload_when_ingestion_is_down_returns_502() -> None:
    """If Ingestion cannot be reached, the gateway answers 502 naming the service."""
    respx.post(f"{INGESTION}/uploads/calls").mock(side_effect=httpx.ConnectError("refused"))
    response = _client().post(
        "/api/uploads/calls", params={"mode": "merge"},
        files={"file": ("c.csv", b"x", "text/csv")},
    )
    assert response.status_code == 502
    assert response.json()["details"] == {"service": "Ingestion"}
