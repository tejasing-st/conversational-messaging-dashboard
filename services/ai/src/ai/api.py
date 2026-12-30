"""HTTP routes for the AI service (spec 3 contracts/ai.md).

No route ever returns the Claude key. When Analytics, Ingestion or Claude cannot be reached the
route answers 502 with a Problem naming the service.
"""

from fastapi import APIRouter, Request
from fastapi.responses import Response

from ai.clients import ServiceUnavailable
from ai.errors import ProblemError
from ai.feature_call import FeatureError
from ai.judge import AI_OFF_MESSAGE, CAP_MESSAGE, JUDGE_LIMIT_MESSAGE, AiOff, judge_summary, run_judge
from ai.budget import PRICES
from ai.models import EvalReport, EvalRequest
from ai.models import (
    AiStatus,
    CallSummary,
    CallSummaryRequest,
    CostLogEntry,
    JudgeRunResult,
    JudgeSummary,
    Problem,
    QuestionRequest,
    QuestionResult,
    SpendReport,
    TakeawaysRequest,
    TakeawaysResult,
)
from ai.evals import run_evals
from ai.questions import answer_question
from ai.summaries import summarise_call
from ai.takeaways import run_takeaways
from ai.spend_report import build_report, render_markdown
from ai.rewrite import RewriteRequest, RewriteResult, run_rewrites

router = APIRouter()
UNAVAILABLE = "The AI judge can't reach the {service} right now. Please try again in a minute."
FEATURE_UNAVAILABLE = "Can't reach the {service} right now. Please try again in a minute."
SERVICE_WORDS = {"Analytics": "analytics service", "Ingestion": "call data",
                 "Claude": "Claude AI model"}


def _unavailable(error: ServiceUnavailable, template: str = UNAVAILABLE) -> ProblemError:
    """Turn a backend failure into a 502 Problem naming the service."""
    words = SERVICE_WORDS.get(error.service, error.service)
    return ProblemError(502, template.format(service=words), {"service": error.service})


@router.get("/ai/status", response_model=AiStatus, tags=["ai"])
def ai_status(request: Request) -> AiStatus:
    """Whether AI is on, the model, and spend so far (never the key)."""
    state = request.app.state
    settings, store, budget = state.settings, state.store, state.budget
    judge_reached, cap_reached = budget.judge_limit_reached(), budget.cap_reached()
    message = None
    if not settings.ai_enabled:
        message = AI_OFF_MESSAGE
    elif cap_reached:
        message = CAP_MESSAGE
    elif judge_reached:
        message = JUDGE_LIMIT_MESSAGE
    return AiStatus(
        ai_enabled=settings.ai_enabled, model=settings.model, models=dict(settings.models),
        judge_spend_usd=store.spend("judge"), judge_limit_usd=settings.judge_limit_usd,
        total_spend_usd=store.spend() + settings.spend_offset_usd,
        project_cap_usd=settings.project_cap_usd, limit_reached=judge_reached or cap_reached,
        cap_reached=cap_reached,
        message=message,
    )


@router.post(
    "/ai/judge-runs",
    response_model=JudgeRunResult,
    responses={409: {"model": Problem, "description": "AI is off (no key)"},
               502: {"model": Problem, "description": "Analytics, Ingestion or Claude down"}},
    tags=["ai"],
)
async def judge_runs(request: Request) -> JudgeRunResult:
    """Judge the sample, skipping calls already scored for the same version (FR-218 to FR-221)."""
    state = request.app.state
    try:
        return await run_judge(settings=state.settings, store=state.store, budget=state.budget,
                               model=state.model_client, analytics=state.analytics,
                               ingestion=state.ingestion)
    except AiOff as error:
        raise ProblemError(409, str(error)) from error
    except ServiceUnavailable as error:
        raise _unavailable(error) from error


@router.get(
    "/ai/judge-summary",
    response_model=JudgeSummary,
    responses={502: {"model": Problem, "description": "Analytics service unreachable"}},
    tags=["ai"],
)
async def get_judge_summary(request: Request) -> JudgeSummary:
    """Stored verdicts for the current sample; never calls the model."""
    state = request.app.state
    try:
        return await judge_summary(settings=state.settings, store=state.store,
                                   analytics=state.analytics)
    except ServiceUnavailable as error:
        raise _unavailable(error) from error


@router.post(
    "/ai/rewrites",
    response_model=RewriteResult,
    responses={409: {"model": Problem, "description": "AI is off (no key)"},
               502: {"model": Problem, "description": "Claude unreachable"}},
    tags=["ai"],
)
async def rewrites(body: RewriteRequest, request: Request) -> RewriteResult:
    """Rewrite sample transcripts once (FR-206). Used only by scripts/rewrite_transcripts.py."""
    state = request.app.state
    try:
        return await run_rewrites(settings=state.settings, budget=state.budget,
                                  model=state.model_client, request=body)
    except AiOff as error:
        raise ProblemError(409, str(error)) from error
    except ServiceUnavailable as error:
        raise _unavailable(error) from error


@router.get("/ai/cost-log", response_model=list[CostLogEntry], tags=["ai"])
def cost_log(request: Request) -> list[CostLogEntry]:
    """Every logged AI call, newest first."""
    return [CostLogEntry(**row.__dict__) for row in request.app.state.store.list_costs()]


@router.post(
    "/ai/questions",
    response_model=QuestionResult,
    responses={409: {"model": Problem, "description": "AI is off (no key) or the $250 cap"},
               422: {"model": Problem, "description": "Empty question or over 500 characters"},
               502: {"model": Problem, "description": "Analytics, Ingestion or Claude down"}},
    tags=["ai"],
)
async def questions(body: QuestionRequest, request: Request) -> QuestionResult:
    """Read a marketer's question and answer it through Analytics (spec 4 F10)."""
    state = request.app.state
    try:
        return await answer_question(settings=state.settings, store=state.store,
                                     budget=state.budget, model=state.model_client,
                                     analytics=state.analytics, ingestion=state.ingestion,
                                     request=body)
    except FeatureError as error:
        details = {"fields": ["question"]} if error.status == 422 else None
        raise ProblemError(error.status, error.message, details) from error
    except ServiceUnavailable as error:
        raise _unavailable(error, FEATURE_UNAVAILABLE) from error


@router.get("/ai/spend", response_model=SpendReport, tags=["ai"])
def spend(request: Request) -> SpendReport:
    """What AI has cost so far against the $250 cap; works with no key (spec 4 F11)."""
    state = request.app.state
    return build_report(state.store, state.settings)


@router.get(
    "/ai/spend/report.md",
    response_class=Response,
    responses={200: {"content": {"text/markdown": {}},
                     "description": "The spend report as a markdown download"}},
    tags=["ai"],
)
def spend_report_markdown(request: Request) -> Response:
    """The same spend report as a markdown file download (spec 4 F11)."""
    state = request.app.state
    text = render_markdown(build_report(state.store, state.settings))
    return Response(content=text, media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="ai-spend.md"'})


@router.post(
    "/ai/takeaways",
    response_model=TakeawaysResult,
    responses={409: {"model": Problem, "description": "AI is off, the $250 cap, or no figures"},
               502: {"model": Problem, "description": "Analytics, Ingestion or Claude down"}},
    tags=["ai"],
)
async def takeaways(body: TakeawaysRequest, request: Request) -> TakeawaysResult:
    """Write checked plain-English takeaways for the Dashboard or Spend page (spec 4 F12)."""
    state = request.app.state
    try:
        return await run_takeaways(settings=state.settings, store=state.store,
                                   budget=state.budget, model=state.model_client,
                                   analytics=state.analytics, ingestion=state.ingestion,
                                   request=body)
    except FeatureError as error:
        raise ProblemError(error.status, error.message) from error
    except ServiceUnavailable as error:
        raise _unavailable(error, FEATURE_UNAVAILABLE) from error


@router.post(
    "/ai/call-summaries",
    response_model=CallSummary,
    responses={404: {"model": Problem, "description": "Unknown call or no conversation data"},
               409: {"model": Problem, "description": "AI is off (no key) or the $250 cap"},
               502: {"model": Problem,
                     "description": "Ingestion or Claude down, or the answer was unusable"}},
    tags=["ai"],
)
async def call_summaries(body: CallSummaryRequest, request: Request) -> CallSummary:
    """Summarise one call: what happened, what went well, what could be better (spec 4 F12)."""
    state = request.app.state
    try:
        return await summarise_call(settings=state.settings, store=state.store,
                                    budget=state.budget, model=state.model_client,
                                    ingestion=state.ingestion, request=body)
    except FeatureError as error:
        raise ProblemError(error.status, error.message) from error
    except ServiceUnavailable as error:
        raise _unavailable(error, FEATURE_UNAVAILABLE) from error


@router.post(
    "/ai/evals",
    response_model=EvalReport,
    responses={409: {"model": Problem, "description": "AI is off (no key) or the $250 cap"},
               422: {"model": Problem, "description": "A model is not in the price table"},
               502: {"model": Problem, "description": "Analytics, Ingestion or Claude down"}},
    tags=["ai"],
)
async def evals(body: EvalRequest, request: Request) -> EvalReport:
    """Run the golden eval set on the given models (constitution IX; paid, logged as "eval")."""
    unknown = [m for m in body.models if m not in PRICES]
    if unknown:
        raise ProblemError(422, f"Unknown model: {', '.join(unknown)}.")
    state = request.app.state
    try:
        return await run_evals(settings=state.settings, budget=state.budget,
                               model=state.model_client, analytics=state.analytics,
                               ingestion=state.ingestion, models=body.models)
    except FeatureError as error:
        raise ProblemError(error.status, error.message) from error
    except ServiceUnavailable as error:
        raise _unavailable(error, FEATURE_UNAVAILABLE) from error
