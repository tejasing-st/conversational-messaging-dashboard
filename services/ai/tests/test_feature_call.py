"""Shared AI-call runner for spec 4 features (task T010; data-model.md "States")."""

import asyncio

import pytest
from fakes import QueueModelClient, failure, parsed_result
from pydantic import BaseModel

from ai.budget import Budget
from ai.clients import ServiceUnavailable
from ai.config import Settings
from ai.feature_call import (
    CAP_MESSAGE,
    FEATURES,
    NEAR_CAP_MESSAGE,
    FeatureError,
    call_model,
    cached,
)
from ai.model_client import ClaudeUnavailable
from ai.store import Store


class Out(BaseModel):
    """Tiny output model for the tests."""

    text: str


def _setup(tmp_path, key="sk-ant-test", offset=0.0):
    """Settings, store and budget for one test."""
    settings = Settings(api_key=key, db_path=tmp_path / "ai.db", spend_offset_usd=offset)
    store = Store(settings.db_path)
    budget = Budget(store, settings.judge_limit_usd, settings.project_cap_usd, offset)
    return settings, store, budget


def _call(settings, budget, model, feature="question"):
    """Run call_model once with fixed prompt values."""
    return asyncio.run(call_model(settings=settings, budget=budget, model=model,
                                  feature=FEATURES[feature], system="sys", prompt="hello",
                                  output_model=Out, max_tokens=500))


def test_cache_hit_skips_everything() -> None:
    """A saved result is returned as cached, with no compute call."""
    calls = []

    async def compute():
        """Record the call and return a fresh result."""
        calls.append(1)
        return {"v": 2}

    result, was_cached = asyncio.run(cached(lambda: {"v": 1}, compute))
    assert (result, was_cached, calls) == ({"v": 1}, True, [])
    result, was_cached = asyncio.run(cached(lambda: None, compute))
    assert (result, was_cached, calls) == ({"v": 2}, False, [1])


def test_successful_call_is_logged_with_purpose(tmp_path) -> None:
    """Every usage part is logged with the feature's purpose; the cost is returned."""
    settings, store, budget = _setup(tmp_path)
    model = QueueModelClient([parsed_result(Out(text="ok"), 1000, 100)])
    for feature, purpose in (("question", "question"),):
        out = _call(settings, budget, model, feature)
        assert out.parsed == Out(text="ok")
        assert out.cost_usd == pytest.approx((1000 * 2 + 100 * 10) / 1_000_000)
    assert [row.purpose for row in store.list_costs()] == ["question"]
    assert budget.reserved_usd == 0


@pytest.mark.parametrize(("feature", "purpose"), [("question", "question"),
                                                  ("insights", "insights"),
                                                  ("call_summary", "call_summary")])
def test_each_feature_logs_its_purpose(tmp_path, feature, purpose) -> None:
    """Questions, takeaways and summaries log purposes question, insights and call_summary."""
    settings, store, budget = _setup(tmp_path)
    _call(settings, budget, QueueModelClient([parsed_result(Out(text="x"))]), feature)
    assert store.list_costs()[0].purpose == purpose


def test_unusable_answer_is_still_logged(tmp_path) -> None:
    """A refusal returns no parsed output but its cost is logged."""
    settings, store, budget = _setup(tmp_path)
    out = _call(settings, budget, QueueModelClient([failure("refusal", 800, 0)]))
    assert out.parsed is None and out.stop_reason == "refusal"
    assert len(store.list_costs()) == 1


@pytest.mark.parametrize(("feature", "message"), [
    ("question", "AI questions are off. Add a Claude key to turn them on."),
    ("insights", "AI takeaways are off. Add a Claude key to turn them on."),
    ("call_summary", "AI summaries are off. Add a Claude key to turn them on."),
])
def test_no_key_is_409_with_feature_message(tmp_path, feature, message) -> None:
    """With no key the call is refused before anything is reserved."""
    settings, store, budget = _setup(tmp_path, key=None)
    with pytest.raises(FeatureError) as err:
        _call(settings, budget, QueueModelClient([]), feature)
    assert (err.value.status, err.value.message) == (409, message)
    assert store.list_costs() == []


def test_cap_is_409(tmp_path) -> None:
    """Once logged + offset has reached $250, every call is refused with the cap message."""
    settings, store, budget = _setup(tmp_path, offset=250.0)
    with pytest.raises(FeatureError) as err:
        _call(settings, budget, QueueModelClient([]))
    assert (err.value.status, err.value.message) == (409, CAP_MESSAGE)
    assert CAP_MESSAGE == "AI spend has reached the $250 cap. Nothing else will be sent."


def test_near_cap_is_409_with_its_own_message(tmp_path) -> None:
    """Under the cap but too close for this call's worst case: refused without claiming the cap
    was reached (the status still says cap_reached false, so the wording must match it)."""
    # Questions run on Haiku, so the worst case is a fraction of a cent.
    settings, store, budget = _setup(tmp_path, offset=249.9999)
    assert not budget.cap_reached()
    with pytest.raises(FeatureError) as err:
        _call(settings, budget, QueueModelClient([]))
    assert (err.value.status, err.value.message) == (409, NEAR_CAP_MESSAGE)
    assert store.list_costs() == []


def test_claude_unreachable_releases_reservation(tmp_path) -> None:
    """ClaudeUnavailable gives ServiceUnavailable("Claude") and leaves nothing reserved."""
    settings, store, budget = _setup(tmp_path)

    class Down(QueueModelClient):
        """Model client that cannot reach Claude."""

        async def parse(self, **kwargs):
            """Fail like a network error."""
            raise ClaudeUnavailable("APIConnectionError")

    with pytest.raises(ServiceUnavailable) as err:
        _call(settings, budget, Down([]))
    assert err.value.service == "Claude"
    assert budget.reserved_usd == 0
    assert store.list_costs() == []
