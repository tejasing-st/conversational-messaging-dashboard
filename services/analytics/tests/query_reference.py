"""Independent reference answers for custom questions over sample-data/*.csv (spec 4 SC-301).

Plain code using only the csv module; it imports nothing from the analytics package and follows
the spec 4 metric table (data-model.md MetricKey) directly.
"""

import csv
from collections import defaultdict
from pathlib import Path

SAMPLE = Path(__file__).resolve().parents[3] / "sample-data"


def read(name: str) -> list[dict[str, str]]:
    """Read one sample CSV file as text rows."""
    with open(SAMPLE / name, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def latest(calls: list[dict[str, str]]) -> list[dict[str, str]]:
    """Newest row per call_id (ISO 'Z' text sorts in time order)."""
    newest: dict[str, dict[str, str]] = {}
    for row in calls:
        if row["call_id"] not in newest or row["updated_at"] > newest[row["call_id"]]["updated_at"]:
            newest[row["call_id"]] = row
    return list(newest.values())


def local_day(row: dict[str, str]):
    """The call's start date at its location (IANA timezone from locations.csv; UTC if unknown)."""
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    zones = {loc["location_id"]: loc["timezone"] for loc in read("locations.csv")}
    start = datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
    name = zones.get(row.get("location_id") or "")
    return start.astimezone(ZoneInfo(name) if name else timezone.utc).date()


def ratio(top: float, bottom: float) -> tuple[float | None, float, float]:
    """(value, numerator, denominator); value None when nothing to divide by."""
    return (top / bottom if bottom else None, top, bottom)


def answer_rate(rows) -> tuple:
    """Answered ÷ calls."""
    return ratio(sum(r["answered"] == "true" for r in rows), len(rows))


def booking_rate(rows) -> tuple:
    """Booked ÷ answered calls."""
    answered = [r for r in rows if r["answered"] == "true"]
    return ratio(sum(r["outcome"] == "booked" for r in answered), len(answered))


def non_lead_share_of_calls(rows) -> tuple:
    """Not qualified ÷ calls (grouping other than agent)."""
    return ratio(sum(r["outcome"] == "not_qualified" for r in rows), len(rows))


def group(rows, key) -> dict[str, list[dict[str, str]]]:
    """Group rows by a column."""
    out: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        out[row[key]].append(row)
    return out


def agent_types() -> dict[str, str]:
    """agent_id → human / ai."""
    return {a["agent_id"]: a["type"] for a in read("agents.csv")}


def booking_rate_by_agent_type(rows) -> dict[str, tuple]:
    """Booking rate out of answered calls for human and AI agents."""
    types = agent_types()
    out = {}
    for kind in ("human", "ai"):
        out[kind] = booking_rate([r for r in rows if r["agent_id"] and types.get(r["agent_id"]) == kind])
    return out


def revenue_by_week(rows) -> dict[str, float]:
    """Revenue summed by ISO week start (Monday), from local start dates."""
    from datetime import timedelta

    out: dict[str, float] = defaultdict(float)
    for row in rows:
        day = local_day(row)
        week = (day - timedelta(days=day.weekday())).isoformat()
        out[week] += float(row["revenue_usd"] or 0)
    return dict(out)


def spend_total(rows) -> float:
    """Paid campaigns' daily budgets × days from first to last call date."""
    days = sorted(local_day(r) for r in rows)
    span = (days[-1] - days[0]).days + 1
    return sum(float(c["daily_budget_usd"]) for c in read("campaigns.csv")
               if float(c["daily_budget_usd"]) > 0) * span
