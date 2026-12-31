"""Store and budget tests (spec 3 task T042; research R7, R8; FR-222)."""

import asyncio

import pytest

from ai.budget import Budget, cost_usd, estimate_cost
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
    budget = Budget(store)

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


def test_no_spending_limit(store) -> None:
    """The app sets no limit (2026-12-30): calls are held even past $250 of logged spend
    plus outside spend, and past $15 of judge spend."""
    store.add_cost("claude-sonnet-5-6", "judge", 0, 0, 20.0, None)
    budget = Budget(store, offset=300.0)

    async def go():
        """Hold two calls and check both count as in flight."""
        await budget.reserve("judge", 1.0)
        await budget.reserve("rewrite", 1.0)
        return budget.reserved_usd

    assert asyncio.run(go()) == pytest.approx(2.0)


def test_release_frees_reservation(store) -> None:
    """Releasing a reservation (no call made) frees it."""
    budget = Budget(store)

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
