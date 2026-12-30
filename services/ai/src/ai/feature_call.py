"""Shared runner for spec 4 AI features: questions, takeaways and call summaries.

Every feature request follows the same steps (spec 4 data-model.md "States"; research R12,
R13):

1. Look for a saved result. A hit is returned with no reservation and no model call.
2. On a miss, refuse when no key is set (409, the feature's "off" message) or when the call
   would pass the $250 cap (409).
3. Otherwise reserve the worst-case cost, call the feature's model (Settings.model_for), log
   every usage part with the feature's purpose, prompt version, latency and stop reason, and
   settle the reservation. When Claude can't be reached the reservation is
   released, nothing is logged, and ServiceUnavailable("Claude") is raised.

Spec 4 features have no limit of their own: only the $250 cap applies (FR-323).
"""

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel

from ai.budget import Budget, CallQuality, LimitReached, estimate_cost
from ai.clients import ServiceUnavailable
from ai.config import Settings
from ai.model_client import ClaudeUnavailable, ModelClient

CAP_MESSAGE = "AI spend has reached the $250 cap. Nothing else will be sent."
# Spend is under the cap, but this call's worst-case cost would pass it.
NEAR_CAP_MESSAGE = "AI spend is too close to the $250 cap for this request, so nothing was sent."

T = TypeVar("T")


@dataclass(frozen=True)
class Feature:
    """One spec 4 AI feature: its cost-log purpose and its "off" message."""

    purpose: str
    off_message: str


FEATURES: dict[str, Feature] = {
    "question": Feature("question", "AI questions are off. Add a Claude key to turn them on."),
    "insights": Feature("insights", "AI takeaways are off. Add a Claude key to turn them on."),
    "call_summary": Feature("call_summary",
                            "AI summaries are off. Add a Claude key to turn them on."),
}


class FeatureError(Exception):
    """A feature request refused before any call: carries the HTTP status and plain message."""

    def __init__(self, status: int, message: str) -> None:
        """Create the error.

        Args:
            status: HTTP status to return (409 for "off" and "cap", 404 for unknown calls).
            message: Plain message for the marketer.
        """
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class CallOutcome:
    """What one model call produced: parsed output (or None), stop reason and its cost."""

    parsed: BaseModel | None
    stop_reason: str | None
    cost_usd: float


def elapsed_ms(started: float) -> int:
    """Milliseconds since a time.perf_counter() reading."""
    return int((time.perf_counter() - started) * 1000)


async def cached(lookup: Callable[[], T | None],
                 compute: Callable[[], Awaitable[T]]) -> tuple[T, bool]:
    """Return a saved result when there is one, otherwise compute it.

    Args:
        lookup: Returns the saved result, or None.
        compute: Produces a fresh result (and may save it).

    Returns:
        The result and whether it came from the cache.
    """
    saved = lookup()
    if saved is not None:
        return saved, True
    return await compute(), False


async def call_model(*, settings: Settings, budget: Budget, model: ModelClient | None,
                     feature: Feature, system: str, prompt: str, output_model: type[BaseModel],
                     max_tokens: int, call_id: str | None = None,
                     prompt_version: str | None = None,
                     model_id: str | None = None) -> CallOutcome:
    """Run one guarded, logged model call for a feature.

    Args:
        settings: Service settings (key presence and model name).
        budget: Reservations and the $250 cap.
        model: The model client; None when no key is set.
        feature: The feature making the call.
        system: System prompt.
        prompt: User-turn text.
        output_model: Pydantic model for structured output.
        max_tokens: Output token limit; used for the worst-case reservation.
        call_id: The call the request is about, if any (call summaries).
        prompt_version: The feature's prompt version, logged with the cost.
        model_id: Model to use instead of the purpose's model (the eval runner).

    Returns:
        The parsed output (None when the answer was unusable), stop reason and cost.

    Raises:
        FeatureError: 409 when the key is missing or the cap would be passed.
        ServiceUnavailable: "Claude" when Claude can't be reached.
    """
    if not settings.ai_enabled or model is None:
        raise FeatureError(409, feature.off_message)
    model_id = model_id or settings.model_for(feature.purpose)
    try:
        reservation = await budget.reserve(
            feature.purpose, estimate_cost(model_id, system + prompt, max_tokens))
    except LimitReached as error:
        raise FeatureError(409, CAP_MESSAGE if budget.cap_reached() else NEAR_CAP_MESSAGE) from error
    started = time.perf_counter()
    try:
        result = await model.parse(system=system, prompt=prompt, output_model=output_model,
                                   max_tokens=max_tokens, model=model_id)
    except ClaudeUnavailable as error:
        await budget.release(reservation)
        raise ServiceUnavailable("Claude") from error
    quality = CallQuality(prompt_version=prompt_version,
                          latency_ms=elapsed_ms(started), stop_reason=result.stop_reason)
    cost = await budget.record_usage(reservation, result.usage, call_id=call_id, quality=quality)
    parsed = result.parsed if result.stop_reason == "end_turn" else None
    return CallOutcome(parsed=parsed, stop_reason=result.stop_reason, cost_usd=cost)
