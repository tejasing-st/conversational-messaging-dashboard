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


# Spend view fixtures (spec 2, T002). Calls fall on Oct 10-12, 2026, so the period is 3 days.
SPEND_CAMPAIGNS = [
    {"campaign_id": "cmp_paid", "name": "Paid Search", "channel": "paid_search",
     "daily_budget_usd": 100.0},
    {"campaign_id": "cmp_social", "name": "Social Ads", "channel": "social",
     "daily_budget_usd": 50.0},
    {"campaign_id": "cmp_free", "name": "Organic Site", "channel": "organic",
     "daily_budget_usd": 0.0},
    {"campaign_id": "cmp_idle", "name": "Idle Display", "channel": "display",
     "daily_budget_usd": 20.0},
]
SPEND_LOCATIONS = [
    {"location_id": "loc_a", "name": "Austin", "timezone": "America/Chicago"},
    {"location_id": "loc_b", "name": "Boise", "timezone": "America/Boise"},
]
SPEND_PERIOD_DAYS = 3
# Expected spend over the 3-day period: 300 + 150 + 0 + 60.
SPEND_TOTAL = 510.0


def spend_call(call_id: str, campaign_id: str | None, outcome: str | None, *,
               day: int = 11, location_id: str = "loc_a", channel: str | None = None,
               revenue: float | None = None, updated: str = "2026-10-12T23:00:00Z",
               ) -> dict[str, Any]:
    """Build a call version for spend tests.

    Args:
        call_id: The call ID.
        campaign_id: Campaign ID, or None for a call with no campaign.
        outcome: Outcome code, or None for an empty outcome.
        day: Day of October 2026 the call started (UTC).
        location_id: Location ID.
        channel: Marketing channel; defaults to the campaign's channel (paid_search if unknown).
        revenue: Revenue in US dollars, for booked calls.
        updated: The version's updated_at.

    Returns:
        The call version.
    """
    channels = {c["campaign_id"]: c["channel"] for c in SPEND_CAMPAIGNS}
    return make_call(
        call_id,
        started_at=f"2026-10-{day:02d}T15:00:00Z",
        ended_at=f"2026-10-{day:02d}T15:05:00Z",
        campaign_id=campaign_id,
        marketing_channel=channel or channels.get(campaign_id or "", "paid_search"),
        location_id=location_id,
        answered=outcome not in ("missed", "voicemail"),
        outcome=outcome,
        revenue_usd=revenue,
        updated_at=updated,
    )


def spend_calls() -> list[dict[str, Any]]:
    """Return a small call set covering every campaign row kind.

    Paid Search: 4 calls (2 at each location): booked $300, qualified lead, not qualified,
    missed. Social Ads: 2 calls at Austin: not qualified, not qualified. Organic Site: 1 call at
    Boise, booked $100. Idle Display: no calls. One call with no campaign (organic, Boise, not
    qualified) and one with an unknown campaign (Austin, voicemail). Calls span Oct 10-12.

    Returns:
        Nine call versions, one per call.
    """
    return [
        spend_call("p1", "cmp_paid", "booked", day=10, revenue=300.0),
        spend_call("p2", "cmp_paid", "qualified_lead"),
        spend_call("p3", "cmp_paid", "not_qualified", location_id="loc_b"),
        spend_call("p4", "cmp_paid", "missed", location_id="loc_b", day=12),
        spend_call("s1", "cmp_social", "not_qualified"),
        spend_call("s2", "cmp_social", "not_qualified"),
        spend_call("o1", "cmp_free", "booked", location_id="loc_b", revenue=100.0),
        spend_call("n1", None, "not_qualified", location_id="loc_b", channel="organic"),
        spend_call("u1", "cmp_gone", "voicemail"),
    ]
