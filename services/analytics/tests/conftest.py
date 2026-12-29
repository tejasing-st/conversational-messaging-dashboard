"""Shared test helpers for the Analytics service."""

from typing import Any


def make_call(call_id: str = "c_1", **changes: Any) -> dict[str, Any]:
    """Build a CallVersion dictionary as Ingestion returns it.

    Args:
        call_id: The call ID.
        **changes: Fields to override.

    Returns:
        The call version.
    """
    call = {
        "call_id": call_id,
        "started_at": "2026-10-12T22:01:06Z",
        "ended_at": "2026-10-12T22:06:20Z",
        "duration_seconds": 314,
        "caller_number_hash": "h_a",
        "tracking_number": "+1-555-0111",
        "campaign_id": "cmp_01",
        "marketing_channel": "paid_search",
        "location_id": "loc_01",
        "answered": True,
        "outcome": "booked",
        "revenue_usd": 200.0,
        "agent_id": "agt_1",
        "updated_at": "2026-10-12T22:06:37Z",
    }
    call.update(changes)
    return call


CAMPAIGNS = [
    {"campaign_id": "cmp_01", "name": "Search - Brand", "channel": "paid_search",
     "daily_budget_usd": 150.0},
    {"campaign_id": "cmp_02", "name": "Social - Promo", "channel": "social",
     "daily_budget_usd": 80.0},
]
