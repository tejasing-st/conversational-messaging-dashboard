"""REST client methods added for spec 4 (task T008)."""

import asyncio

import httpx
import pytest
import respx

from ai.clients import AnalyticsClient, IngestionClient, QueryRejected, ServiceUnavailable

A = "http://analytics.test"
I = "http://ingestion.test"


def run(coro):
    """Run a coroutine to completion."""
    return asyncio.run(coro)


@respx.mock
def test_analytics_reads() -> None:
    """Query options, query and the two page views come back as JSON."""
    respx.get(f"{A}/query/options").mock(return_value=httpx.Response(200, json={"metrics": []}))
    route = respx.post(f"{A}/query").mock(return_value=httpx.Response(200, json={"rows": []}))
    respx.get(f"{A}/metrics/summary", params={"version_mode": "all"}).mock(
        return_value=httpx.Response(200, json={"total_calls": 3}))
    respx.get(f"{A}/metrics/spend", params={"version_mode": "latest"}).mock(
        return_value=httpx.Response(200, json={"has_data": True}))
    client = AnalyticsClient(A)
    assert run(client.query_options()) == {"metrics": []}
    assert run(client.query({"metric": "calls"})) == {"rows": []}
    assert route.calls.last.request.content == b'{"metric":"calls"}'
    assert run(client.metrics_summary("all")) == {"total_calls": 3}
    assert run(client.metrics_spend("latest")) == {"has_data": True}


@respx.mock
def test_query_422_is_rejected_with_message() -> None:
    """A 422 from POST /query carries Analytics' plain message."""
    respx.post(f"{A}/query").mock(return_value=httpx.Response(
        422, json={"message": "Unknown filter key: campaigns.", "details": None}))
    with pytest.raises(QueryRejected, match="Unknown filter key"):
        run(AnalyticsClient(A).query({"metric": "calls"}))


@respx.mock
def test_analytics_down_names_service() -> None:
    """Connection errors raise ServiceUnavailable("Analytics")."""
    respx.get(f"{A}/query/options").mock(side_effect=httpx.ConnectError("down"))
    respx.post(f"{A}/query").mock(return_value=httpx.Response(500))
    with pytest.raises(ServiceUnavailable) as err:
        run(AnalyticsClient(A).query_options())
    assert err.value.service == "Analytics"
    with pytest.raises(ServiceUnavailable):
        run(AnalyticsClient(A).query({}))


@respx.mock
def test_ingestion_reads() -> None:
    """Data state, one call's versions, one conversation and agents."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(200, json={"upload_id": 4}))
    respx.get(f"{I}/call-versions", params={"call_id": "c 1/a"}).mock(
        return_value=httpx.Response(200, json=[{"call_id": "c 1/a"}]))
    conv = respx.get(f"{I}/conversations/c%201%2Fa").mock(
        return_value=httpx.Response(200, json={"call_id": "c 1/a"}))
    respx.get(f"{I}/conversations/none").mock(return_value=httpx.Response(404, json={}))
    respx.get(f"{I}/agents").mock(return_value=httpx.Response(200, json=[{"agent_id": "a"}]))
    client = IngestionClient(I)
    assert run(client.data_state()) == {"upload_id": 4}
    assert run(client.call_versions("c 1/a")) == [{"call_id": "c 1/a"}]
    assert run(client.conversation("c 1/a")) == {"call_id": "c 1/a"}
    assert conv.called
    assert run(client.conversation("none")) is None
    assert run(client.agents()) == [{"agent_id": "a"}]


@respx.mock
def test_ingestion_down_names_service() -> None:
    """Connection errors raise ServiceUnavailable("Ingestion")."""
    respx.get(f"{I}/data-state").mock(side_effect=httpx.ConnectError("down"))
    respx.get(f"{I}/conversations/x").mock(return_value=httpx.Response(500))
    with pytest.raises(ServiceUnavailable) as err:
        run(IngestionClient(I).data_state())
    assert err.value.service == "Ingestion"
    with pytest.raises(ServiceUnavailable):
        run(IngestionClient(I).conversation("x"))


@respx.mock
def test_page_views_wait_longer_than_other_reads() -> None:
    """Page figures for takeaways get PAGE_VIEW_TIMEOUT_SECONDS (a big dataset under load can
    take over 10 s); other reads keep READ_TIMEOUT_SECONDS. Found by end-to-end testing on
    12,000 calls, where Paths took 3 s alone and timed out when several pages ran at once."""
    from ai.clients import PAGE_VIEW_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS

    seen: dict[str, float] = {}

    def record(request: httpx.Request) -> httpx.Response:
        seen[request.url.path] = request.extensions["timeout"]["read"]
        return httpx.Response(200, json={"has_data": True})

    for path in ("/metrics/summary", "/metrics/spend", "/metrics/agents", "/metrics/paths",
                 "/metrics/scoring", "/query/options"):
        respx.get(f"{A}{path}").mock(side_effect=record)
    client = AnalyticsClient(A)
    run(client.metrics_summary("latest"))
    run(client.metrics_spend("latest"))
    run(client.metrics_agents("latest"))
    run(client.metrics_paths("latest", "ai"))
    run(client.metrics_scoring("latest"))
    run(client.query_options())
    assert PAGE_VIEW_TIMEOUT_SECONDS == 30.0 and READ_TIMEOUT_SECONDS == 10.0
    for path in ("/metrics/summary", "/metrics/spend", "/metrics/agents", "/metrics/paths", "/metrics/scoring"):
        assert seen[path] == PAGE_VIEW_TIMEOUT_SECONDS, path
    assert seen["/query/options"] == READ_TIMEOUT_SECONDS
