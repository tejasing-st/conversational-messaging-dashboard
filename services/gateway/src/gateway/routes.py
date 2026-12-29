"""Gateway routes and the forwarding helper.

Every gateway route forwards the request unchanged to the owning service and returns
that service's response unchanged (contracts/gateway.md). If a service is unreachable
or too slow, the gateway answers 502 with a plain-language Problem.
"""

from dataclasses import asdict, dataclass
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Request, Response

from gateway.errors import problem_response

router = APIRouter()

READ_TIMEOUT_SECONDS = 10.0
UPLOAD_TIMEOUT_SECONDS = 60.0
JUDGE_TIMEOUT_SECONDS = 240.0
# Spec 4 AI features (questions, takeaways, summaries) make one model call each.
AI_FEATURE_TIMEOUT_SECONDS = 60.0
UNAVAILABLE_MESSAGE = "The dashboard can't reach the data right now. Please try again in a minute."

# Headers that describe the original connection and must not be copied across.
_HOP_HEADERS = {"host", "content-length", "connection", "transfer-encoding", "accept-encoding"}
# Backend response headers copied back to the UI, besides the content type.
_PASSED_HEADERS = ("content-disposition",)


@dataclass(frozen=True)
class Backends:
    """Base URLs of the backend services the gateway forwards to."""

    ingestion: str
    analytics: str
    ai: str

    def as_dict(self) -> dict[str, str]:
        """Return the backend URLs keyed by service name.

        Returns:
            Mapping of service name to base URL.
        """
        return asdict(self)


async def forward(request: Request, target_url: str, timeout: float, service: str) -> Response:
    """Forward a request to a backend service and return its response unchanged.

    Args:
        request: The incoming request from the UI.
        target_url: Full URL on the backend (without query string).
        timeout: Seconds to wait for the backend.
        service: Plain name of the backend, reported in errors (e.g. "Ingestion").

    Returns:
        The backend's status, body and content type; or a 502 Problem if the backend is
        unreachable or does not answer in time.
    """
    headers = {k: v for k, v in request.headers.items() if k.lower() not in _HOP_HEADERS}
    body = await request.body()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            backend = await client.request(
                request.method,
                target_url,
                params=request.query_params,
                content=body,
                headers=headers,
            )
    except httpx.HTTPError:
        return problem_response(502, UNAVAILABLE_MESSAGE, {"service": service})
    # Keep a download header (spec 4 "Download report") so the browser saves the file.
    passed = {name: backend.headers[name] for name in _PASSED_HEADERS if name in backend.headers}
    return Response(
        content=backend.content,
        status_code=backend.status_code,
        media_type=backend.headers.get("content-type"),
        headers=passed,
    )


@router.post("/api/uploads/{file_type}", tags=["uploads"])
async def upload(request: Request, file_type: str) -> Response:
    """Forward a CSV upload to Ingestion (60-second timeout) and return its answer unchanged.

    Ingestion checks file_type, mode and the file itself; the gateway passes them through.
    The documented contract for this route is copied from Ingestion by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(
        request, f"{backends.ingestion}/uploads/{file_type}", UPLOAD_TIMEOUT_SECONDS, "Ingestion"
    )


@router.get("/api/metrics/summary", tags=["metrics"])
async def metrics_summary(request: Request) -> Response:
    """Forward a metrics request to Analytics (10-second timeout) and return its answer unchanged.

    The documented contract for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(
        request, f"{backends.analytics}/metrics/summary", READ_TIMEOUT_SECONDS, "Analytics"
    )


@router.get("/api/metrics/spend", tags=["metrics"])
async def metrics_spend(request: Request) -> Response:
    """Forward a spend view request to Analytics (10-second timeout), unchanged (spec 2).

    The documented contract for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(
        request, f"{backends.analytics}/metrics/spend", READ_TIMEOUT_SECONDS, "Analytics"
    )


@router.get("/api/metrics/agents", tags=["metrics"])
async def metrics_agents(request: Request) -> Response:
    """Forward an Agents page request to Analytics (10-second timeout), unchanged (spec 3).

    The documented contract for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(
        request, f"{backends.analytics}/metrics/agents", READ_TIMEOUT_SECONDS, "Analytics"
    )


@router.get("/api/metrics/paths", tags=["metrics"])
async def metrics_paths(request: Request) -> Response:
    """Forward a Paths page request to Analytics (10-second timeout), unchanged (spec 3).

    The documented contract for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(
        request, f"{backends.analytics}/metrics/paths", READ_TIMEOUT_SECONDS, "Analytics"
    )


@router.get("/api/metrics/scoring", tags=["metrics"])
async def metrics_scoring(request: Request) -> Response:
    """Forward a Scoring page request to Analytics (10-second timeout), unchanged (spec 3).

    The documented contract for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(
        request, f"{backends.analytics}/metrics/scoring", READ_TIMEOUT_SECONDS, "Analytics"
    )


@router.get("/api/ai/status", tags=["ai"])
async def ai_status(request: Request) -> Response:
    """Forward an AI status request to the AI service (10-second timeout), unchanged (spec 3).

    The documented contract for this route is copied from the AI service by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.ai}/ai/status", READ_TIMEOUT_SECONDS, "AI")


@router.post("/api/ai/judge-runs", tags=["ai"])
async def ai_judge_runs(request: Request) -> Response:
    """Forward a judge run to the AI service (240-second timeout), unchanged (spec 3).

    The run judges up to 100 calls, so it gets a longer timeout than reads. The documented
    contract for this route is copied from the AI service by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.ai}/ai/judge-runs", JUDGE_TIMEOUT_SECONDS, "AI")


@router.get("/api/calls/{call_id:path}/history", tags=["calls"])
async def call_history(request: Request, call_id: str) -> Response:
    """Forward a call history request to Analytics (10-second timeout), unchanged.

    The call ID is re-encoded as one path segment so IDs with spaces or slashes survive.
    The documented contract for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    target = f"{backends.analytics}/calls/{quote(call_id, safe='')}/history"
    return await forward(request, target, READ_TIMEOUT_SECONDS, "Analytics")


@router.get("/api/query/options", tags=["query"])
async def query_options(request: Request) -> Response:
    """Forward a question-options request to Analytics (10-second timeout), unchanged (spec 4).

    The documented contract for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(
        request, f"{backends.analytics}/query/options", READ_TIMEOUT_SECONDS, "Analytics"
    )


@router.post("/api/query", tags=["query"])
async def query(request: Request) -> Response:
    """Forward a structured question to Analytics (10-second timeout), unchanged (spec 4).

    The Ask page's dropdowns use this route directly, with no AI call. The documented contract
    for this route is copied from Analytics by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.analytics}/query", READ_TIMEOUT_SECONDS, "Analytics")


@router.post("/api/ai/questions", tags=["ai"])
async def ai_questions(request: Request) -> Response:
    """Forward a marketer's question to the AI service (60-second timeout), unchanged (spec 4).

    The documented contract for this route is copied from the AI service by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.ai}/ai/questions", AI_FEATURE_TIMEOUT_SECONDS, "AI")


@router.get("/api/ai/spend", tags=["ai"])
async def ai_spend(request: Request) -> Response:
    """Forward an AI spend report request to the AI service (10-second timeout), unchanged.

    The documented contract for this route is copied from the AI service by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.ai}/ai/spend", READ_TIMEOUT_SECONDS, "AI")


@router.get("/api/ai/spend/report.md", tags=["ai"])
async def ai_spend_report(request: Request) -> Response:
    """Forward the markdown spend report download (10-second timeout), keeping its headers.

    The documented contract for this route is copied from the AI service by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.ai}/ai/spend/report.md", READ_TIMEOUT_SECONDS, "AI")


@router.post("/api/ai/takeaways", tags=["ai"])
async def ai_takeaways(request: Request) -> Response:
    """Forward a takeaways request to the AI service (60-second timeout), unchanged (spec 4).

    The documented contract for this route is copied from the AI service by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.ai}/ai/takeaways", AI_FEATURE_TIMEOUT_SECONDS, "AI")


@router.post("/api/ai/call-summaries", tags=["ai"])
async def ai_call_summaries(request: Request) -> Response:
    """Forward a call summary request to the AI service (60-second timeout), unchanged (spec 4).

    The documented contract for this route is copied from the AI service by `make openapi`.
    """
    backends: Backends = request.app.state.backends
    return await forward(request, f"{backends.ai}/ai/call-summaries", AI_FEATURE_TIMEOUT_SECONDS,
                         "AI")
