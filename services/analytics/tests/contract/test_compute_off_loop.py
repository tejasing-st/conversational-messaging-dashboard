"""Page computations run in a worker thread, not on the event loop.

Found by end-to-end testing on 12,000 calls: one Paths computation (about 3 s) on the event loop
held up every other request, so small reads such as /query/options timed out in the AI service
while several pages were asked for at once.
"""

import asyncio

import httpx
import pytest
import respx
from conftest import AGENTS, scoring_calls, scoring_conversations
from fastapi.testclient import TestClient

import analytics.api as api
from analytics.main import create_app

INGESTION = "http://ingestion.test"


@respx.mock
@pytest.mark.parametrize(("name", "path"), [("compute_paths_view", "/metrics/paths"),
                                             ("compute_agents_view", "/metrics/agents")])
def test_page_compute_runs_off_the_event_loop(monkeypatch, name: str, path: str) -> None:
    """The compute function sees no running event loop (it is in a worker thread)."""
    respx.get(f"{INGESTION}/call-versions").mock(return_value=httpx.Response(200, json=scoring_calls()))
    respx.get(f"{INGESTION}/conversations").mock(
        return_value=httpx.Response(200, json=scoring_conversations()))
    respx.get(f"{INGESTION}/agents").mock(return_value=httpx.Response(200, json=AGENTS))
    respx.get(f"{INGESTION}/locations").mock(return_value=httpx.Response(200, json=[]))
    real = getattr(api, name)
    seen: list[bool] = []

    def spy(*args, **kwargs):
        try:
            asyncio.get_running_loop()
            seen.append(True)
        except RuntimeError:
            seen.append(False)
        return real(*args, **kwargs)

    monkeypatch.setattr(api, name, spy)
    response = TestClient(create_app(ingestion_url=INGESTION)).get(path, params={"version_mode": "latest"})
    assert response.status_code == 200
    assert seen == [False]
