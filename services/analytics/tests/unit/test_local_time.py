"""Calls are counted on their location's local date (spec 1 FR-016, Session 2026-12-31).

A call that starts at 01:30 UTC on Oct 12 at a Chicago location happened on the evening of
Oct 11 there, so the marketer's "calls per day" puts it on Oct 11. A call whose location or
timezone is unknown falls back to its UTC date.
"""

from datetime import date

from analytics.local_time import local_date, zones_by_location
from analytics.metrics import compute_summary
from analytics.query import compute_query
from analytics.query_models import StructuredQuestion
from analytics.spend import compute_period

LOCATIONS = [
    {"location_id": "loc_chi", "name": "Chicago", "timezone": "America/Chicago"},
    {"location_id": "loc_bad", "name": "Broken", "timezone": "Not/AZone"},
]


def _call(cid: str, started_at: str, location_id: str | None = "loc_chi") -> dict:
    """A minimal answered call version."""
    return {"call_id": cid, "updated_at": "2026-10-13T00:00:00Z", "started_at": started_at,
            "location_id": location_id, "answered": True, "outcome": "booked",
            "duration_seconds": 60, "revenue_usd": 100.0, "campaign_id": None,
            "marketing_channel": "paid_search", "agent_id": None}


def test_zones_skip_unknown_timezones() -> None:
    """Only valid IANA names become zones; a bad name is left out (UTC fallback)."""
    zones = zones_by_location(LOCATIONS)
    assert set(zones) == {"loc_chi"}


def test_local_date_uses_the_location_timezone() -> None:
    """01:30 UTC on Oct 12 is Oct 11 in Chicago."""
    zones = zones_by_location(LOCATIONS)
    assert local_date(_call("a", "2026-10-12T01:30:00Z"), zones) == date(2026, 10, 11)


def test_local_date_falls_back_to_utc() -> None:
    """No location, an unknown location or a bad timezone: the UTC date is used."""
    zones = zones_by_location(LOCATIONS)
    for loc in (None, "loc_missing", "loc_bad"):
        assert local_date(_call("a", "2026-10-12T01:30:00Z", loc), zones) == date(2026, 10, 12)


def test_dashboard_calls_by_day_use_local_dates() -> None:
    """The calls-per-day chart counts each call on its location's date."""
    calls = [_call("a", "2026-10-12T01:30:00Z"), _call("b", "2026-10-12T18:00:00Z")]
    summary = compute_summary(calls, [], locations=LOCATIONS)
    assert [(d.date, d.count) for d in summary.calls_by_day] == [
        (date(2026, 10, 11), 1), (date(2026, 10, 12), 1)]


def test_spend_period_uses_local_dates() -> None:
    """The spend period's first and last day are local dates too."""
    zones = zones_by_location(LOCATIONS)
    period = compute_period([_call("a", "2026-10-12T01:30:00Z"),
                             _call("b", "2026-10-12T18:00:00Z")], zones)
    assert period is not None
    assert (period.start, period.end, period.days) == (date(2026, 10, 11), date(2026, 10, 12), 2)


def test_ask_by_day_and_date_filter_use_local_dates() -> None:
    """Questions group and filter by the same local dates as the dashboard."""
    calls = [_call("a", "2026-10-12T01:30:00Z"), _call("b", "2026-10-12T18:00:00Z")]
    question = StructuredQuestion.model_validate(
        {"metric": "calls", "group_by": "day",
         "filters": {"date_from": "2026-10-11", "date_to": "2026-10-11"}})
    answer = compute_query(question, calls, [], LOCATIONS, [], [])
    assert [(row.key, row.value.value) for row in answer.rows] == [("2026-10-11", 1)]
