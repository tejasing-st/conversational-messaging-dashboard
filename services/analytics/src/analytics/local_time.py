"""Local call dates (spec 1 FR-016; spec 4 FR-302).

Each location has an IANA timezone. A call is counted on the date it started at its location,
because that is the day the marketer and the business saw it: a call at 8 pm in Los Angeles is
an evening call, not a call on the next UTC day. Every "per day", date filter and data period in
Analytics uses this one rule, so the dashboard, the spend period and Ask always agree. A call
with no location, an unknown location or an unreadable timezone falls back to its UTC date.
"""

from collections.abc import Mapping
from datetime import date, datetime, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

Zones = Mapping[str, tzinfo]


def zones_by_location(locations: list[dict[str, Any]]) -> dict[str, tzinfo]:
    """Timezone per location ID; locations with an unreadable timezone are left out.

    Args:
        locations: Locations as Ingestion returns them (location_id, name, timezone).

    Returns:
        Location ID to timezone.
    """
    zones: dict[str, tzinfo] = {}
    for location in locations:
        try:
            zones[location["location_id"]] = ZoneInfo(location.get("timezone") or "")
        except (ZoneInfoNotFoundError, ValueError):
            continue
    return zones


def started_utc(call: dict[str, Any]) -> datetime:
    """A call's start time in UTC (a value without a zone is taken as UTC)."""
    parsed = datetime.fromisoformat(call["started_at"])
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def local_date(call: dict[str, Any], zones: Zones | None) -> date:
    """The date a call started at its location, or its UTC date when the zone is unknown.

    Args:
        call: A call version with started_at and location_id.
        zones: Location ID to timezone; None means UTC for every call.

    Returns:
        The call's local start date.
    """
    start = started_utc(call)
    zone = (zones or {}).get(call.get("location_id") or "")
    return start.astimezone(zone).date() if zone else start.date()
