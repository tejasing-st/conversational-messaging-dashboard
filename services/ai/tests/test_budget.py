"""Store and budget tests (spec 3 task T042; research R7, R8; FR-221, FR-222)."""

import asyncio

import pytest

from ai.budget import Budget, LimitReached, cost_usd, estimate_cost
from ai.store import Store


@pytest.fixture
def store(tmp_path) -> Store:
    """An empty AI store."""
    return Store(tmp_path / "ai.db")


def test_cost_from_usage_and_price_table() -> None:
    """Sonnet 5.6 costs $2 per million input and $10 per million output tokens."""
    assert cost_usd("claude-sonnet-5-6", 1_000_000, 0) == pytest.approx(2.0)
    assert cost_usd("claude-sonnet-5-6", 1500, 150) == pytest.approx(0.0045)


def test_unknown_model_priced_high() -> None:
    """A model missing from the table is priced at the highest listed rate (never under)."""
    assert cost_usd("some-new-model", 1_000_000, 1_000_000) >= 30.0


def test_estimate_covers_worst_case() -> None:
    """The estimate counts text length × 1.3 and the full max_tokens of output."""
    est = estimate_cost("claude-sonnet-5-6", "x" * 4000, 1000)
    assert est == pytest.approx((4000 / 4 * 1.3) * 2 / 1e6 + 1000 * 10 / 1e6)


def test_record_logs_entry(store) -> None:
    """A recorded call is logged with model, purpose, tokens, cost and call_id."""
    budget = Budget(store, judge_limit=15, project_cap=250, offset=0)

    async def go():
        """Run the concurrent reservations under test."""
        res = await budget.reserve("judge", 0.05)
        return await budget.record(res, "claude-sonnet-5-6", 1500, 150, call_id="c_1")

    entry = asyncio.run(go())
    assert (entry.model, entry.purpose, entry.input_tokens, entry.output_tokens) == (
        "claude-sonnet-5-6", "judge", 1500, 150)
    assert entry.cost_usd == pytest.approx(0.0045)
    assert entry.call_id == "c_1"
    assert store.list_costs()[0].cost_usd == pytest.approx(0.0045)
    assert budget.reserved_usd == 0


def test_judge_stops_at_judge_limit(store) -> None:
    """A judge reservation that would pass $15 of judge spend is refused."""
    store.add_cost("claude-sonnet-5-6", "judge", 0, 0, 14.99, None)
    budget = Budget(store, judge_limit=15, project_cap=250, offset=0)
    with pytest.raises(LimitReached) as err:
        asyncio.run(budget.reserve("judge", 0.02))
    assert err.value.kind == "judge"


def test_rewrite_ignores_judge_limit(store) -> None:
    """Rewrite calls are not stopped by the judge limit."""
    store.add_cost("claude-sonnet-5-6", "judge", 0, 0, 15.0, None)
    budget = Budget(store, judge_limit=15, project_cap=250, offset=0)
    asyncio.run(budget.reserve("rewrite", 1.0))


def test_cap_includes_offset(store) -> None:
    """All calls stop at $250 counting logged spend plus AI_SPEND_OFFSET_USD."""
    store.add_cost("claude-sonnet-5-6", "rewrite", 0, 0, 10.0, None)
    budget = Budget(store, judge_limit=15, project_cap=250, offset=239.99)
    with pytest.raises(LimitReached) as err:
        asyncio.run(budget.reserve("rewrite", 0.02))
    assert err.value.kind == "cap"


def test_reservations_count_until_replaced(store) -> None:
    """Open reservations count toward the limit; recording replaces them by the actual cost."""
    budget = Budget(store, judge_limit=1.0, project_cap=250, offset=0)

    async def go():
        """Run the concurrent reservations under test."""
        first = await budget.reserve("judge", 0.6)
        with pytest.raises(LimitReached):
            await budget.reserve("judge", 0.6)
        await budget.record(first, "claude-sonnet-5-6", 1000, 100)
        await budget.reserve("judge", 0.6)

    asyncio.run(go())


def test_release_frees_reservation(store) -> None:
    """Releasing a reservation (no call made) frees it."""
    budget = Budget(store, judge_limit=1.0, project_cap=250, offset=0)

    async def go():
        """Run the concurrent reservations under test."""
        res = await budget.reserve("judge", 0.9)
        await budget.release(res)
        assert budget.reserved_usd == 0

    asyncio.run(go())


def test_spend_totals(store) -> None:
    """Judge spend and total spend come from the cost log."""
    store.add_cost("m", "judge", 0, 0, 1.25, None)
    store.add_cost("m", "rewrite", 0, 0, 2.0, None)
    assert store.spend("judge") == pytest.approx(1.25)
    assert store.spend() == pytest.approx(3.25)
