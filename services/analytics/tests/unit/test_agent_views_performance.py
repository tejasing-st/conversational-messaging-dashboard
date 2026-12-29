"""Speed check for the Agents, Paths and Scoring calculations over the sample data (T064; SC-206).

Each page must load in under 2 seconds end to end; the calculation alone must take under half a
second so fetching from Ingestion, the gateway hop and drawing fit in the rest.
"""

import time

import pytest
from sample_reference import as_ingestion_rows, read_sample

from analytics.agents import compute_agents_view
from analytics.models import AgentTypeFilter, VersionMode
from analytics.paths import compute_paths_view
from analytics.scoring import compute_scoring_view, judge_sample

LIMIT_SECONDS = 0.5


@pytest.fixture(scope="module")
def data():
    """Sample calls, conversations, agents and locations in the shape Ingestion returns."""
    convs = [{"call_id": r["call_id"], "steps": r["steps"].split("|"),
              "objection_raised": r["objection_raised"] == "true", "transcript": r["transcript"]}
             for r in read_sample("conversations.csv")]
    agents = [{**a, "name": a["name"] or None} for a in read_sample("agents.csv")]
    return (as_ingestion_rows(read_sample("calls.csv")), convs, agents,
            read_sample("locations.csv"))


def _timed(run) -> float:
    """Seconds one call of run() takes."""
    started = time.perf_counter()
    run()
    return time.perf_counter() - started


@pytest.mark.parametrize("mode", [VersionMode.latest, VersionMode.all])
def test_agents_view_is_fast(data, mode) -> None:
    """compute_agents_view over the sample runs in under 0.5 s."""
    calls, convs, agents, locations = data
    elapsed = _timed(lambda: compute_agents_view(calls, convs, agents, locations, mode))
    assert elapsed < LIMIT_SECONDS, f"{mode.value}: {elapsed:.3f}s"


@pytest.mark.parametrize("mode", [VersionMode.latest, VersionMode.all])
@pytest.mark.parametrize("agent_type", list(AgentTypeFilter))
def test_paths_view_is_fast(data, mode, agent_type) -> None:
    """compute_paths_view over the sample runs in under 0.5 s for every filter."""
    calls, convs, agents, _ = data
    elapsed = _timed(lambda: compute_paths_view(calls, convs, agents, mode, agent_type))
    assert elapsed < LIMIT_SECONDS, f"{mode.value}/{agent_type.value}: {elapsed:.3f}s"


@pytest.mark.parametrize("mode", [VersionMode.latest, VersionMode.all])
def test_scoring_view_is_fast(data, mode) -> None:
    """compute_scoring_view over the sample runs in under 0.5 s."""
    calls, convs, agents, _ = data
    elapsed = _timed(lambda: compute_scoring_view(calls, convs, agents, mode, None))
    assert elapsed < LIMIT_SECONDS, f"{mode.value}: {elapsed:.3f}s"


def test_judge_sample_is_fast(data) -> None:
    """Picking the 100-call judge sample runs in under 0.5 s."""
    calls, convs, agents, _ = data
    elapsed = _timed(lambda: judge_sample(calls, convs, agents))
    assert elapsed < LIMIT_SECONDS, f"{elapsed:.3f}s"
