"""Contract tests for version_mode on GET /metrics/summary (T056).

Per contracts/analytics.openapi.yaml: version_mode is required and is "latest" or "all";
anything else is a 422 Problem.
"""

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from analytics.main import create_app
from conftest import CAMPAIGNS, make_call

INGESTION = "http://ingestion.test"


def _client() -> TestClient:
    """Build an Analytics client pointing at a fake Ingestion."""
    return TestClient(create_app(ingestion_url=INGESTION))


@respx.mock
def test_all_mode_counts_every_version() -> None:
    """version_mode=all counts both versions of a call and echoes the mode."""
    calls = [
        make_call("c_1", updated_at="2026-10-12T00:00:00Z"),
        make_call("c_1", updated_at="2026-10-13T00:00:00Z"),
    ]
    respx.get(f"{INGESTION}/call-versions").mock(return_value=httpx.Response(200, json=calls))
    respx.get(f"{INGESTION}/campaigns").mock(return_value=httpx.Response(200, json=CAMPAIGNS))
    respx.get(f"{INGESTION}/locations").mock(return_value=httpx.Response(200, json=[]))
    client = _client()
    all_body = client.get("/metrics/summary", params={"version_mode": "all"}).json()
    assert (all_body["version_mode"], all_body["total_calls"]) == ("all", 2)
    latest_body = client.get("/metrics/summary", params={"version_mode": "latest"}).json()
    assert (latest_body["version_mode"], latest_body["total_calls"]) == ("latest", 1)


@pytest.mark.parametrize("params", [{"version_mode": "newest"}, {"version_mode": ""}, {}])
def test_invalid_or_missing_version_mode_is_422_problem(params) -> None:
    """An unknown, empty or missing version_mode gives a 422 Problem naming the field."""
    response = _client().get("/metrics/summary", params=params)
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"message", "details"}
    assert "version_mode" in body["message"]
