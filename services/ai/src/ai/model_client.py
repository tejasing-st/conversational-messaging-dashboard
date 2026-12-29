"""Claude model client for the AI service (spec 3 research R7).

Uses the official anthropic SDK (async) with the key passed explicitly, so no other credential
source is used by accident. Requests use structured output (`messages.parse` with a Pydantic
model), effort `medium` set explicitly, and server-side refusal fallbacks
(`fallbacks="default"`, beta `server-side-fallback-2026-07-01`). The raw response is read too,
so token usage is logged even when the answer cannot be parsed.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic
from pydantic import BaseModel

FALLBACK_BETA = "server-side-fallback-2026-07-01"
EFFORT = "medium"


class ClaudeUnavailable(Exception):
    """Raised when Claude cannot be reached or rejects the request (key, network, overload)."""


@dataclass(frozen=True)
class ModelUsage:
    """Tokens one model used for part of a request (the serving model, or a fallback hop)."""

    model: str
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class ModelResult:
    """What a model request produced."""

    parsed: BaseModel | None = None
    stop_reason: str | None = None
    usage: list[ModelUsage] = field(default_factory=list)
    model: str | None = None


class ModelClient(Protocol):
    """Interface the judge and rewrite use; tests pass a fake."""

    async def parse(self, *, system: str, prompt: str, output_model: type[BaseModel],
                    max_tokens: int) -> ModelResult:
        """Send one request and return its parsed output, stop reason and usage."""
        ...


def usage_entries(data: dict[str, Any]) -> list[ModelUsage]:
    """Split a raw response's usage by model.

    When the response has per-iteration usage (for example a declined hop followed by a
    fallback model), each iteration is priced at its own model; otherwise the top-level usage is
    priced at the response's model.

    Args:
        data: The raw response JSON.

    Returns:
        Usage entries.
    """
    model = data.get("model") or ""
    usage = data.get("usage") or {}
    iterations = usage.get("iterations") or []
    entries = [
        ModelUsage(model=it.get("model") or model, input_tokens=int(it.get("input_tokens") or 0),
                   output_tokens=int(it.get("output_tokens") or 0))
        for it in iterations if it.get("type") in ("message", "fallback_message")
    ]
    if entries:
        return entries
    return [ModelUsage(model=model, input_tokens=int(usage.get("input_tokens") or 0),
                       output_tokens=int(usage.get("output_tokens") or 0))]


class AnthropicModelClient:
    """Real client; created only when a key is configured."""

    def __init__(self, api_key: str, model: str) -> None:
        """Create the client.

        Args:
            api_key: The Claude key (never logged).
            model: Model ID, e.g. claude-sonnet-5-6.
        """
        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model

    async def parse(self, *, system: str, prompt: str, output_model: type[BaseModel],
                    max_tokens: int) -> ModelResult:
        """Send one structured-output request.

        Returns:
            Parsed output (None unless stop_reason is end_turn and the answer matches the
            schema), the stop reason, and usage by model.

        Raises:
            ClaudeUnavailable: On connection errors, timeouts or any error status from the API.
        """
        try:
            raw = await self._client.beta.messages.with_raw_response.parse(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": EFFORT},
                output_format=output_model,
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except (anthropic.APIConnectionError, anthropic.APIStatusError) as error:
            # Network, timeout, key, rate-limit or server problem: the run stops with a 502.
            raise ClaudeUnavailable(type(error).__name__) from error
        data = await raw.json()
        stop_reason = data.get("stop_reason")
        result = {"stop_reason": stop_reason, "usage": usage_entries(data),
                  "model": data.get("model")}
        if stop_reason != "end_turn":
            return ModelResult(**result)
        try:
            message = await raw.parse()
            parsed = next((block.parsed_output for block in message.content
                           if getattr(block, "type", None) == "text"
                           and getattr(block, "parsed_output", None) is not None), None)
        except Exception:  # the answer did not match the schema
            return ModelResult(**{**result, "stop_reason": "invalid_output"})
        if parsed is None:
            return ModelResult(**{**result, "stop_reason": "invalid_output"})
        return ModelResult(parsed=parsed, **result)
