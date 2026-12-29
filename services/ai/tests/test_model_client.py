"""Tests for how raw model responses are priced by model (spec 3 research R7)."""

from ai.model_client import ModelUsage, usage_entries


def test_top_level_usage_priced_at_response_model() -> None:
    """Without iterations the top-level usage belongs to the response's model."""
    data = {"model": "claude-sonnet-5-6", "usage": {"input_tokens": 1200, "output_tokens": 80}}
    assert usage_entries(data) == [ModelUsage("claude-sonnet-5-6", 1200, 80)]


def test_fallback_iterations_priced_per_model() -> None:
    """A declined hop and the fallback model that served the answer are logged separately."""
    data = {
        "model": "claude-sonnet-5",
        "usage": {"input_tokens": 2400, "output_tokens": 120, "iterations": [
            {"type": "message", "model": "claude-sonnet-5-6", "input_tokens": 1200,
             "output_tokens": 10},
            {"type": "fallback_message", "model": "claude-sonnet-5", "input_tokens": 1200,
             "output_tokens": 110},
        ]},
    }
    assert usage_entries(data) == [ModelUsage("claude-sonnet-5-6", 1200, 10),
                                   ModelUsage("claude-sonnet-5", 1200, 110)]
