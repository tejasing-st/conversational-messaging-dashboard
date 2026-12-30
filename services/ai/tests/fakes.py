"""Fake model client for tests: no test ever calls the real Claude model."""

from collections.abc import Callable
from typing import Any

from ai.model_client import ModelResult, ModelUsage

FAKE_MODEL = "claude-sonnet-5-6"


class FakeModelClient:
    """Returns scripted results and records every request it receives."""

    def __init__(self, respond: Callable[[str, str], ModelResult] | None = None) -> None:
        """Create the fake.

        Args:
            respond: Function (system, prompt) → ModelResult; defaults to a "Good" verdict.
        """
        self.requests: list[dict[str, Any]] = []
        self._respond = respond or (lambda _s, _p: verdict("Good", "All key steps happened."))

    async def parse(self, *, system: str, prompt: str, output_model: type, max_tokens: int,
                    model: str | None = None) -> ModelResult:
        """Record the request and return the scripted result."""
        self.requests.append({"system": system, "prompt": prompt, "output_model": output_model,
                              "max_tokens": max_tokens, "model": model})
        return self._respond(system, prompt)


def verdict(band: str, reason: str, input_tokens: int = 1000, output_tokens: int = 100,
            model: str = FAKE_MODEL) -> ModelResult:
    """A successful judge result with the given band."""
    from ai.judge import JudgeVerdict

    return ModelResult(parsed=JudgeVerdict(band=band, reason=reason), stop_reason="end_turn",
                       usage=[ModelUsage(model=model, input_tokens=input_tokens,
                                         output_tokens=output_tokens)],
                       model=model)


def failure(stop_reason: str, input_tokens: int = 1000, output_tokens: int = 0) -> ModelResult:
    """A result the judge cannot use (refusal, schema_enforcement_failed, max_tokens, ...)."""
    return ModelResult(parsed=None, stop_reason=stop_reason,
                       usage=[ModelUsage(model=FAKE_MODEL, input_tokens=input_tokens,
                                         output_tokens=output_tokens)],
                       model=FAKE_MODEL)


def parsed_result(parsed: Any, input_tokens: int = 1000, output_tokens: int = 200,
                  model: str = FAKE_MODEL) -> ModelResult:
    """A successful structured-output result carrying any parsed model (spec 4 features)."""
    return ModelResult(parsed=parsed, stop_reason="end_turn",
                       usage=[ModelUsage(model=model, input_tokens=input_tokens,
                                         output_tokens=output_tokens)],
                       model=model)


class QueueModelClient(FakeModelClient):
    """Returns queued results in order, recording each request (spec 4 tests)."""

    def __init__(self, results: list[ModelResult] | None = None) -> None:
        """Create the fake with results to return, one per call."""
        super().__init__()
        self.results = list(results or [])

    async def parse(self, *, system: str, prompt: str, output_model: type, max_tokens: int,
                    model: str | None = None) -> ModelResult:
        """Record the request and return the next queued result."""
        self.requests.append({"system": system, "prompt": prompt, "output_model": output_model,
                              "max_tokens": max_tokens, "model": model})
        if not self.results:
            raise AssertionError("QueueModelClient called more times than results were queued")
        return self.results.pop(0)
