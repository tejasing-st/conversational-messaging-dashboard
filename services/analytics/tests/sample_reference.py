"""Independent reference calculation over sample-data/*.csv (SC-002).

Deliberately simple code that reads the CSV files directly and imports nothing from the
analytics package, so its numbers can check the dashboard's calculations.
"""

import csv
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

SAMPLE = Path(__file__).resolve().parents[3] / "sample-data"

OUTCOME_ORDER = [
    ("booked", "Booked"), ("qualified_lead", "Qualified lead"),
    ("not_qualified", "Not qualified"), ("missed", "Missed"), ("voicemail", "Voicemail"),
    ("", "Unknown / not yet classified"),
]


def read_sample(name: str) -> list[dict[str, str]]:
    """Read one sample CSV file as rows of text.

    Args:
        name: File name in sample-data/.

    Returns:
        Rows keyed by column name.
    """
    with open(SAMPLE / name, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _when(text: str) -> datetime:
    """Parse a sample timestamp as an aware UTC datetime.

    Args:
        text: ISO 8601 text.

    Returns:
        The UTC datetime.
    """
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def reference_numbers(raw_calls: list[dict[str, str]], raw_campaigns: list[dict[str, str]],
                      mode: str) -> dict:
    """Compute reference numbers from CSV rows.

    Args:
        raw_calls: Rows from calls.csv.
        raw_campaigns: Rows from campaigns.csv.
        mode: "latest" (newest row per call_id) or "all" (every row).

    Returns:
        Totals, counters and day list used by the comparison tests.
    """
    if mode == "latest":
        newest: dict[str, dict[str, str]] = {}
        for row in raw_calls:
            current = newest.get(row["call_id"])
            if current is None or _when(row["updated_at"]) > _when(current["updated_at"]):
                newest[row["call_id"]] = row
        rows = list(newest.values())
    else:
        rows = list(raw_calls)

    days = Counter(_when(r["started_at"]).date() for r in rows)
    by_day = []
    day, last = min(days), max(days)
    while day <= last:
        by_day.append((day, days.get(day, 0)))
        day += timedelta(days=1)

    names = {c["campaign_id"]: c["name"] for c in raw_campaigns}
    campaigns: Counter = Counter()
    for r in rows:
        if not r["campaign_id"]:
            campaigns["No campaign"] += 1
        elif r["campaign_id"] in names:
            campaigns[names[r["campaign_id"]]] += 1
        else:
            campaigns["Unknown campaign"] += 1

    return {
        "total": len(rows),
        "answered": sum(1 for r in rows if r["answered"].lower() == "true"),
        "revenue": sum(float(r["revenue_usd"]) for r in rows if r["revenue_usd"]),
        "booked": sum(1 for r in rows if r["outcome"] == "booked"),
        "booked_answered": sum(1 for r in rows
                               if r["outcome"] == "booked" and r["answered"].lower() == "true"),
        "seconds": sum(int(r["duration_seconds"]) for r in rows),
        "outcomes": Counter(r["outcome"] for r in rows),
        "by_day": by_day,
        "campaigns": campaigns,
    }


def as_ingestion_rows(raw_calls: list[dict[str, str]]) -> list[dict]:
    """Convert CSV text rows into the JSON shape Ingestion returns.

    Args:
        raw_calls: Rows from calls.csv.

    Returns:
        Call versions with typed values.
    """
    return [
        {
            **r,
            "duration_seconds": int(r["duration_seconds"]),
            "answered": r["answered"].lower() == "true",
            "campaign_id": r["campaign_id"] or None,
            "outcome": r["outcome"] or None,
            "revenue_usd": float(r["revenue_usd"]) if r["revenue_usd"] else None,
            "agent_id": r["agent_id"] or None,
        }
        for r in raw_calls
    ]


def as_ingestion_campaigns(raw_campaigns: list[dict[str, str]]) -> list[dict]:
    """Convert campaign CSV rows into the JSON shape Ingestion returns.

    Args:
        raw_campaigns: Rows from campaigns.csv.

    Returns:
        Campaigns with typed budgets.
    """
    return [{**c, "daily_budget_usd": float(c["daily_budget_usd"])} for c in raw_campaigns]
