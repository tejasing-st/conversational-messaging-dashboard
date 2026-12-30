"""One-off rewrite of sample transcripts into natural dialogue (spec 3 FR-206, research R2).

Used only by scripts/rewrite_transcripts.py at build time; the result is saved into
sample-data/conversations.csv, so normal runs never call the model for this. Each request is
reserved against the $250 project cap (which counts AI_SPEND_OFFSET_USD) and logged with
purpose "rewrite". Only the transcript text comes back: steps, outcome and the objection flag
are inputs the model must follow, never outputs, so they cannot change.
"""

import asyncio
import time

from pydantic import BaseModel, Field

from ai.budget import Budget, CallQuality, LimitReached, estimate_cost
from ai.clients import ServiceUnavailable
from ai.config import Settings
from ai.feature_call import elapsed_ms
from ai.judge import AI_OFF_MESSAGE, CAP_MESSAGE, FAILURE_REASONS, OUTCOME_NAMES, STEP_NAMES, AiOff
from ai.model_client import ClaudeUnavailable, ModelClient

MAX_ITEMS = 120
# Bump when SYSTEM_PROMPT or build_prompt changes; logged with every call (constitution IX).
PROMPT_VERSION = "rewrite-v1"
MAX_TOKENS = 2000
PARALLEL = 8
COULD_NOT_REWRITE = "AI could not rewrite"
SKIPPED_REASON = "Not sent: the $250 project cap would be passed."

SYSTEM_PROMPT = """You write realistic sample transcripts of inbound phone calls to a \
home-services business (heating, cooling, plumbing). You are given the steps the agent took, in \
order, the call's outcome, whether the caller raised an objection, and a rough draft.

Rewrite the draft into a natural, varied conversation between "Agent:" and "Caller:".
Rules:
- Keep exactly the given steps, in the given order; add no other step and skip none. For \
example, if "Offer booking" is not listed, the agent never offers to book.
- The conversation must end in the given outcome.
- Include an objection from the caller only if told one was raised.
- Do not use real names, phone numbers, emails or street addresses.
- Write everything on one line, each turn starting with "Agent:" or "Caller:".
- Keep it under 1,200 characters."""


class RewriteItem(BaseModel):
    """One sample call to rewrite (data-model.md RewriteRequest)."""

    call_id: str
    steps: list[str] = Field(description="Step codes in order; kept as given")
    outcome: str | None = Field(default=None, description="Outcome code; kept as given")
    objection_raised: bool
    transcript: str = Field(description="Current template transcript")


class RewriteRequest(BaseModel):
    """Up to 120 calls per request."""

    items: list[RewriteItem] = Field(max_length=MAX_ITEMS)


class RewriteOutcome(BaseModel):
    """The new transcript for one call, or the original when it was not rewritten."""

    call_id: str
    transcript: str
    status: str = Field(description='"rewritten", "failed" or "skipped"')
    reason: str | None = None


class RewriteResult(BaseModel):
    """Every item's result in request order, plus the cost of this request."""

    results: list[RewriteOutcome]
    cost_usd: float
    message: str | None = None


class RewrittenTranscript(BaseModel):
    """Structured answer the model must return."""

    transcript: str = Field(description="The rewritten conversation on one line")


def build_prompt(item: RewriteItem) -> str:
    """Write the user message for one call.

    Args:
        item: The call's steps, outcome, objection flag and draft.

    Returns:
        The prompt text.
    """
    steps = "\n".join(f"Step {i}: {STEP_NAMES.get(s, s)}" for i, s in enumerate(item.steps, 1))
    outcome = OUTCOME_NAMES.get(item.outcome, item.outcome)
    objection = "yes" if item.objection_raised else "no"
    return (f"Outcome: {outcome}\nCaller raised an objection: {objection}\n\n"
            f"Steps in order:\n{steps}\n\nDraft:\n{item.transcript}")


def _failed(item: RewriteItem, stop_reason: str | None) -> RewriteOutcome:
    """Keep the original transcript and say why the answer could not be used."""
    why = FAILURE_REASONS.get(stop_reason or "", f"the answer ended with '{stop_reason}'")
    return RewriteOutcome(call_id=item.call_id, transcript=item.transcript, status="failed",
                          reason=f"{COULD_NOT_REWRITE}: {why}.")


async def run_rewrites(*, settings: Settings, budget: Budget, model: ModelClient,
                       request: RewriteRequest) -> RewriteResult:
    """Rewrite each item's transcript, up to 8 at a time.

    Args:
        settings: Service settings.
        budget: Spend guard and cost log.
        model: Model client (real or fake).
        request: The calls to rewrite.

    Returns:
        One result per item in request order; items not sent because of the cap are
        "skipped" and keep their original text.

    Raises:
        AiOff: No key configured.
        ServiceUnavailable: Claude could not be reached.
    """
    if not settings.ai_enabled:
        raise AiOff(AI_OFF_MESSAGE)
    gate = asyncio.Semaphore(PARALLEL)
    state = {"cost": 0.0, "capped": False}

    async def rewrite_one(item: RewriteItem) -> RewriteOutcome:
        """Reserve, rewrite and log one transcript; skipped once the cap is reached."""
        async with gate:
            skipped = RewriteOutcome(call_id=item.call_id, transcript=item.transcript,
                                     status="skipped", reason=SKIPPED_REASON)
            if state["capped"]:
                return skipped
            prompt = build_prompt(item)
            try:
                reservation = await budget.reserve(
                    "rewrite", estimate_cost(settings.model_for("rewrite"),
                                             SYSTEM_PROMPT + prompt, MAX_TOKENS))
            except LimitReached:
                state["capped"] = True
                return skipped
            started = time.perf_counter()
            try:
                result = await model.parse(system=SYSTEM_PROMPT, prompt=prompt,
                                           output_model=RewrittenTranscript,
                                           max_tokens=MAX_TOKENS,
                                           model=settings.model_for("rewrite"))
            except ClaudeUnavailable as error:
                await budget.release(reservation)
                raise ServiceUnavailable("Claude") from error
            quality = CallQuality(PROMPT_VERSION, elapsed_ms(started), result.stop_reason)
            state["cost"] += await budget.record_usage(reservation, result.usage,
                                                       call_id=item.call_id, quality=quality)
            text = getattr(result.parsed, "transcript", "") or ""
            if result.stop_reason != "end_turn" or not text.strip():
                return _failed(item, result.stop_reason if result.parsed is None else "invalid_output")
            return RewriteOutcome(call_id=item.call_id, transcript=" ".join(text.split()),
                                  status="rewritten")

    results = await asyncio.gather(*(rewrite_one(item) for item in request.items))
    return RewriteResult(results=list(results), cost_usd=state["cost"],
                         message=CAP_MESSAGE if state["capped"] else None)
