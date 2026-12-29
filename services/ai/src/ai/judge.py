"""The AI judge: bands sample calls Good / OK / Poor from transcript, steps and details.

Spec 3 FR-218 to FR-221, research R9. The sample comes from Analytics (always the latest
version of each call). Verdicts are cached by call + version, so a repeat run costs nothing;
failed calls are retried on the next run. Up to 8 calls are judged at a time. Every request is
reserved against the budget first and logged after.
"""

import asyncio
from typing import Any, Literal

from pydantic import BaseModel, Field

from ai.budget import Budget, LimitReached, cost_usd, estimate_cost
from ai.clients import ServiceUnavailable
from ai.config import Settings
from ai.model_client import ClaudeUnavailable, ModelClient
from ai.models import JudgeRunResult, JudgeSummary, Verdict
from ai.store import Store

AI_OFF_MESSAGE = "AI scoring is off. Add a Claude key to turn it on."
AI_COULD_NOT_SCORE = "AI could not score"
JUDGE_LIMIT_MESSAGE = ("AI judge spend has reached the $15 limit, so no more calls were scored. "
                       "Results so far are kept.")
CAP_MESSAGE = ("AI spend has reached the $250 project cap, so no more AI calls will be made. "
               "Results so far are kept.")
MAX_TOKENS = 1000
PARALLEL = 8
BANDS = ("Good", "OK", "Poor")
STEP_NAMES = {
    "greeting": "Greeting", "identify_need": "Identify need", "qualify": "Qualify",
    "quote_price": "Quote price", "handle_objection": "Handle objection",
    "confirm_details": "Confirm details", "offer_booking": "Offer booking", "wrap_up": "Wrap-up",
}
OUTCOME_NAMES = {
    "booked": "Booked", "qualified_lead": "Qualified lead", "not_qualified": "Not qualified",
    "missed": "Missed", "voicemail": "Voicemail", None: "No outcome recorded",
}
FAILURE_REASONS = {
    "refusal": "the model declined to answer",
    "schema_enforcement_failed": "the answer did not match the expected format",
    "invalid_output": "the answer did not match the expected format",
    "max_tokens": "the answer was cut off",
}

SYSTEM_PROMPT = """You review inbound phone calls to a home-services business and rate how well \
the agent handled each call.

Rate the call as exactly one of:
- Good: the agent understood the caller's need, qualified them, handled any objection, and \
offered a booking; the call ended as a booking or a qualified lead.
- OK: the agent did part of the job well (for example understood and qualified the caller) but \
missed something that mattered, or the result was a qualified lead without a booking offer.
- Poor: the agent missed most of what matters: the need was unclear, the caller was not \
qualified, or no booking was offered when one was possible.

Judge from the transcript, the steps and the call details together. Give one short sentence \
explaining the rating, in plain words a marketing manager would understand."""


class JudgeVerdict(BaseModel):
    """Structured answer the model must return."""

    band: Literal["Good", "OK", "Poor"] | str = Field(description="Good, OK or Poor")
    reason: str = Field(description="One sentence explaining the rating")


class AiOff(Exception):
    """Raised when a judge run is asked for but no Claude key is configured."""


def build_prompt(call: dict[str, Any], conversation: dict[str, Any]) -> str:
    """Write the user message for one call.

    Args:
        call: The call version (outcome, duration, channel).
        conversation: Its conversation (steps, objection flag, transcript).

    Returns:
        The prompt text.
    """
    steps = " → ".join(STEP_NAMES.get(s, s) for s in conversation["steps"])
    objection = "yes" if conversation.get("objection_raised") else "no"
    minutes = round((call.get("duration_seconds") or 0) / 60, 1)
    return (
        f"Call details:\n- Outcome: {OUTCOME_NAMES.get(call.get('outcome'), call.get('outcome'))}"
        f"\n- Duration: {minutes} minutes\n- Marketing channel: {call.get('marketing_channel')}"
        f"\n- Caller raised an objection: {objection}\n\nSteps in order: {steps}\n\n"
        f"Transcript:\n{conversation.get('transcript') or '(no transcript)'}"
    )


def _failure_reason(stop_reason: str | None) -> str:
    """Plain failure text for an unusable answer."""
    why = FAILURE_REASONS.get(stop_reason or "", f"the answer ended with '{stop_reason}'")
    return f"{AI_COULD_NOT_SCORE}: {why}."


async def run_judge(*, settings: Settings, store: Store, budget: Budget, model: ModelClient,
                    analytics: Any, ingestion: Any) -> JudgeRunResult:
    """Judge every sample call not yet scored for its current version.

    Args:
        settings: Service settings.
        store: Where verdicts are kept.
        budget: Spend guard.
        model: Model client (real or fake).
        analytics: Client with judge_sample().
        ingestion: Client with call_versions() and conversations().

    Returns:
        Counts, this run's cost and spend so far; limit_reached and message when the judge
        limit or project cap stopped the run part-way.

    Raises:
        AiOff: No key configured.
        ServiceUnavailable: Analytics, Ingestion or Claude could not be reached.
    """
    if not settings.ai_enabled:
        raise AiOff(AI_OFF_MESSAGE)
    sample = await analytics.judge_sample()
    keys = [(item["call_id"], item["updated_at"]) for item in sample]
    stored = store.get_results(keys)
    todo = [item for item in sample
            if stored.get((item["call_id"], item["updated_at"])) is None
            or stored[(item["call_id"], item["updated_at"])].status != "scored"]
    skipped = len(sample) - len(todo)
    counts = {"scored": 0, "failed": 0, "cost": 0.0}
    stop: dict[str, str | None] = {"kind": None}

    if todo:
        calls_raw, convs_raw = await asyncio.gather(ingestion.call_versions(),
                                                    ingestion.conversations())
        calls = {(c["call_id"], c["updated_at"]): c for c in calls_raw}
        convs = {c["call_id"]: c for c in convs_raw}
        gate = asyncio.Semaphore(PARALLEL)

        async def judge_one(item: dict[str, Any]) -> None:
            async with gate:
                if stop["kind"]:
                    return
                key = (item["call_id"], item["updated_at"])
                call, conversation = calls.get(key), convs.get(item["call_id"])
                if call is None or conversation is None:
                    store.save_result(*key, "failed", None,
                                      f"{AI_COULD_NOT_SCORE}: the call data was not found.",
                                      None, 0.0)
                    counts["failed"] += 1
                    return
                prompt = build_prompt(call, conversation)
                try:
                    reservation = await budget.reserve(
                        "judge", estimate_cost(settings.model, SYSTEM_PROMPT + prompt, MAX_TOKENS))
                except LimitReached as limit:
                    stop["kind"] = limit.kind
                    return
                try:
                    result = await model.parse(system=SYSTEM_PROMPT, prompt=prompt,
                                               output_model=JudgeVerdict, max_tokens=MAX_TOKENS)
                except ClaudeUnavailable as error:
                    await budget.release(reservation)
                    raise ServiceUnavailable("Claude") from error
                call_cost = 0.0
                for i, part in enumerate(result.usage):
                    if i == 0:
                        await budget.record(reservation, part.model, part.input_tokens,
                                            part.output_tokens, call_id=item["call_id"])
                    else:
                        budget.store.add_cost(part.model, "judge", part.input_tokens,
                                              part.output_tokens,
                                              cost_usd(part.model, part.input_tokens,
                                                       part.output_tokens), item["call_id"])
                    call_cost += cost_usd(part.model, part.input_tokens, part.output_tokens)
                if not result.usage:
                    await budget.release(reservation)
                counts["cost"] += call_cost
                parsed = result.parsed
                if result.stop_reason == "end_turn" and parsed is not None \
                        and getattr(parsed, "band", None) in BANDS:
                    store.save_result(*key, "scored", parsed.band, parsed.reason, result.model,
                                      call_cost)
                    counts["scored"] += 1
                else:
                    reason = (_failure_reason(result.stop_reason) if parsed is None
                              else f"{AI_COULD_NOT_SCORE}: the answer was not Good, OK or Poor.")
                    store.save_result(*key, "failed", None, reason, result.model, call_cost)
                    counts["failed"] += 1

        await asyncio.gather(*(judge_one(item) for item in todo))

    message = {"judge": JUDGE_LIMIT_MESSAGE, "cap": CAP_MESSAGE}.get(stop["kind"] or "")
    return JudgeRunResult(
        scored_now=counts["scored"], skipped_cached=skipped, failed_now=counts["failed"],
        run_cost_usd=counts["cost"], judge_spend_usd=store.spend("judge"),
        judge_limit_usd=settings.judge_limit_usd, limit_reached=stop["kind"] is not None,
        message=message,
    )


async def judge_summary(*, settings: Settings, store: Store, analytics: Any) -> JudgeSummary:
    """Stored verdicts for the current sample; never calls the model.

    Args:
        settings: Service settings.
        store: Where verdicts are kept.
        analytics: Client with judge_sample().

    Returns:
        The summary (no agreement math; Analytics does that).

    Raises:
        ServiceUnavailable: Analytics could not be reached.
    """
    spend = store.spend("judge")
    if not settings.ai_enabled:
        return JudgeSummary(ai_enabled=False, has_run=False, sample_size=0, verdicts=[],
                            judge_spend_usd=spend, judge_limit_usd=settings.judge_limit_usd,
                            message=AI_OFF_MESSAGE)
    sample = await analytics.judge_sample()
    stored = store.get_results([(i["call_id"], i["updated_at"]) for i in sample])
    verdicts = []
    for item in sample:
        row = stored.get((item["call_id"], item["updated_at"]))
        if row is not None:
            verdicts.append(Verdict(call_id=item["call_id"], updated_at=item["updated_at"],
                                    rule_band=item["rule_band"], status=row.status,
                                    judge_band=row.band, reason=row.reason))
    message = JUDGE_LIMIT_MESSAGE if spend >= settings.judge_limit_usd else None
    return JudgeSummary(ai_enabled=True, has_run=bool(verdicts), sample_size=len(sample),
                        verdicts=verdicts, judge_spend_usd=spend,
                        judge_limit_usd=settings.judge_limit_usd, message=message)
