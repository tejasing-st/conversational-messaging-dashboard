"""HTTP routes for the Analytics service.

Each request fetches fresh data from Ingestion (Analytics stores nothing) and computes the
answer. If Ingestion cannot be reached, the route answers 502 with a plain-language Problem.
"""

import asyncio

from fastapi import APIRouter, Query, Request

from analytics.agents import compute_agents_view
from analytics.errors import ProblemError
from analytics.history import build_history
from analytics.ingestion_client import IngestionClient, IngestionUnavailable
from analytics.metrics import compute_summary
from analytics.paths import compute_paths_view
from analytics.models import (
    AgentsView,
    AgentTypeFilter,
    PathsView,
    CallHistory,
    MetricsSummary,
    Problem,
    SpendView,
    VersionMode,
)
from analytics.spend import compute_spend_view

router = APIRouter()


def _ingestion(request: Request) -> IngestionClient:
    """Return the app's Ingestion client.

    Args:
        request: The incoming request.

    Returns:
        The IngestionClient attached to the app.
    """
    return request.app.state.ingestion


@router.get(
    "/metrics/summary",
    response_model=MetricsSummary,
    responses={
        422: {"model": Problem, "description": "Invalid version_mode"},
        502: {"model": Problem, "description": "Ingestion service unreachable"},
    },
    tags=["metrics"],
)
async def metrics_summary(
    request: Request,
    version_mode: VersionMode = Query(
        ..., description="latest = one version per call; all = every version"
    ),
) -> MetricsSummary:
    """Return the core dashboard metrics (spec FR-012 to FR-017a)."""
    client = _ingestion(request)
    try:
        calls, campaigns = await asyncio.gather(
            client.fetch_call_versions(), client.fetch_campaigns()
        )
    except IngestionUnavailable as error:
        raise ProblemError(502, str(error), {"service": "Ingestion"}) from error
    return compute_summary(calls, campaigns, version_mode)


@router.get(
    "/metrics/spend",
    response_model=SpendView,
    responses={
        422: {"model": Problem, "description": "Invalid version_mode"},
        502: {"model": Problem, "description": "Ingestion service unreachable"},
    },
    tags=["metrics"],
)
async def metrics_spend(
    request: Request,
    version_mode: VersionMode = Query(
        ..., description="latest = one version per call; all = every version"
    ),
) -> SpendView:
    """Return the spend and non-lead view (spec 2 FR-101 to FR-123)."""
    client = _ingestion(request)
    try:
        calls, campaigns, locations = await asyncio.gather(
            client.fetch_call_versions(), client.fetch_campaigns(), client.fetch_locations()
        )
    except IngestionUnavailable as error:
        raise ProblemError(502, str(error), {"service": "Ingestion"}) from error
    return compute_spend_view(calls, campaigns, locations, version_mode)


@router.get(
    "/metrics/agents",
    response_model=AgentsView,
    responses={
        422: {"model": Problem, "description": "Invalid version_mode"},
        502: {"model": Problem, "description": "Ingestion service unreachable"},
    },
    tags=["metrics"],
)
async def metrics_agents(
    request: Request,
    version_mode: VersionMode = Query(
        ..., description="latest = one version per call; all = every version"
    ),
) -> AgentsView:
    """Return the Agents page: human vs AI groups and every agent (spec 3 FR-207 to FR-209)."""
    client = _ingestion(request)
    try:
        calls, conversations, agents, locations = await asyncio.gather(
            client.fetch_call_versions(), client.fetch_conversations(), client.fetch_agents(),
            client.fetch_locations(),
        )
    except IngestionUnavailable as error:
        raise ProblemError(502, str(error), {"service": "Ingestion"}) from error
    return compute_agents_view(calls, conversations, agents, locations, version_mode)


@router.get(
    "/metrics/paths",
    response_model=PathsView,
    responses={
        422: {"model": Problem, "description": "Invalid version_mode or agent_type"},
        502: {"model": Problem, "description": "Ingestion service unreachable"},
    },
    tags=["metrics"],
)
async def metrics_paths(
    request: Request,
    version_mode: VersionMode = Query(
        ..., description="latest = one version per call; all = every version"
    ),
    agent_type: AgentTypeFilter = Query(
        AgentTypeFilter.all, description="all, human or ai agents' calls"
    ),
) -> PathsView:
    """Return the Paths page: step sequences and their booking rates (spec 3 FR-210 to FR-214)."""
    client = _ingestion(request)
    try:
        calls, conversations, agents = await asyncio.gather(
            client.fetch_call_versions(), client.fetch_conversations(), client.fetch_agents(),
        )
    except IngestionUnavailable as error:
        raise ProblemError(502, str(error), {"service": "Ingestion"}) from error
    return compute_paths_view(calls, conversations, agents, version_mode, agent_type)


@router.get(
    "/calls/{call_id:path}/history",
    response_model=CallHistory,
    responses={
        404: {"model": Problem, "description": "No call with this ID"},
        502: {"model": Problem, "description": "Ingestion service unreachable"},
    },
    tags=["calls"],
)
async def call_history(request: Request, call_id: str) -> CallHistory:
    """Return every version of one call in update-time order (spec FR-019)."""
    client = _ingestion(request)
    try:
        calls, campaigns, locations = await asyncio.gather(
            client.fetch_call_versions(), client.fetch_campaigns(), client.fetch_locations()
        )
    except IngestionUnavailable as error:
        raise ProblemError(502, str(error), {"service": "Ingestion"}) from error
    history = build_history(call_id, calls, campaigns, locations)
    if history is None:
        raise ProblemError(
            404, f"No call found with ID '{call_id}'. Check the ID and try again.",
            {"call_id": call_id},
        )
    return history
