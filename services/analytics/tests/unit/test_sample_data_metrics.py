"""Independent-calculation check of every metric over the sample data, latest mode (T044, SC-002).

The reference numbers below are computed with separate, deliberately simple code that reads
sample-data/*.csv directly and imports nothing from the analytics package. Only the final
comparison calls compute_summary (fed with the same rows as Ingestion would return them).
"""

import csv
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

SAMPLE = Path(__file__).resolve().parents[4] / "sample-data"

OUTCOME_ORDER = [
    ("booked", "Booked"), ("qualified_lead", "Qualified lead"),
    ("not_qualified", "Not qualified"), ("missed", "Missed"), ("voicemail", "Voicemail"),
    ("", "Unknown / not yet classified"),
]


def _read(name: str) -> list[dict[str, str]]:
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
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed.astimezone(timezone.utc)


@pytest.fixture(scope="module")
def raw_calls() -> list[dict[str, str]]:
    """All rows of the sample calls file."""
    return _read("calls.csv")


@pytest.fixture(scope="module")
def raw_campaigns() -> list[dict[str, str]]:
    """All rows of the sample campaigns file."""
    return _read("campaigns.csv")


@pytest.fixture(scope="module")
def reference(raw_calls, raw_campaigns) -> dict:
    """Reference numbers computed independently from the CSV rows."""
    newest: dict[str, dict[str, str]] = {}
    for row in raw_calls:
        current = newest.get(row["call_id"])
        if current is None or _when(row["updated_at"]) > _when(current["updated_at"]):
            newest[row["call_id"]] = row
    rows = list(newest.values())
    total = len(rows)
    answered = sum(1 for r in rows if r["answered"].lower() == "true")
    revenue = sum(float(r["revenue_usd"]) for r in rows if r["revenue_usd"])
    booked = sum(1 for r in rows if r["outcome"] == "booked")
    seconds = sum(int(r["duration_seconds"]) for r in rows)
    outcomes = Counter(r["outcome"] for r in rows)

    days = Counter(_when(r["started_at"]).date() for r in rows)
    first, last = min(days), max(days)
    by_day = []
    day = first
    while day <= last:
        by_day.append((day, days.get(day, 0)))
        day += timedelta(days=1)

    names = {c["campaign_id"]: c["name"] for c in raw_campaigns}
    campaign_counts: Counter = Counter()
    for r in rows:
        if not r["campaign_id"]:
            campaign_counts["No campaign"] += 1
        elif r["campaign_id"] in names:
            campaign_counts[names[r["campaign_id"]]] += 1
        else:
            campaign_counts["Unknown campaign"] += 1

    return {
        "total": total, "answered": answered, "revenue": revenue, "booked": booked,
        "seconds": seconds, "outcomes": outcomes, "by_day": by_day,
        "campaigns": campaign_counts,
    }


def _as_ingestion_rows(raw_calls: list[dict[str, str]]) -> list[dict]:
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


@pytest.fixture(scope="module")
def summary(raw_calls, raw_campaigns):
    """The dashboard summary for the sample data in latest mode."""
    from analytics.metrics import compute_summary

    campaigns = [{**c, "daily_budget_usd": float(c["daily_budget_usd"])} for c in raw_campaigns]
    return compute_summary(_as_ingestion_rows(raw_calls), campaigns)


def test_total_calls_is_5000(summary, reference) -> None:
    """Latest mode counts each of the 5,000 calls once (SC-003)."""
    assert reference["total"] == 5000
    assert summary.total_calls == reference["total"]


def test_answer_rate(summary, reference) -> None:
    """Answer rate matches answered ÷ total."""
    assert summary.answer_rate.value == pytest.approx(reference["answered"] / reference["total"])
    assert summary.answer_rate.numerator == reference["answered"]


def test_outcome_breakdown(summary, reference) -> None:
    """Every outcome count and share matches, including Unknown / not yet classified."""
    expected = [(label, reference["outcomes"].get(code, 0)) for code, label in OUTCOME_ORDER]
    assert [(b.label, b.count) for b in summary.outcome_breakdown] == expected
    for item, (_, count) in zip(summary.outcome_breakdown, expected):
        assert item.share == pytest.approx(count / reference["total"])
    assert reference["outcomes"].get("", 0) > 0


def test_revenue_metrics(summary, reference) -> None:
    """Total revenue, revenue per call and average booking value match."""
    assert summary.total_revenue == pytest.approx(reference["revenue"], abs=0.01)
    assert summary.revenue_per_call.value == pytest.approx(reference["revenue"] / reference["total"])
    assert summary.average_booking_value.value == pytest.approx(
        reference["revenue"] / reference["booked"]
    )
    assert summary.average_booking_value.denominator == reference["booked"]


def test_average_duration(summary, reference) -> None:
    """Average call length matches total seconds ÷ total calls."""
    assert summary.average_duration_seconds.value == pytest.approx(
        reference["seconds"] / reference["total"]
    )


def test_calls_by_day(summary, reference) -> None:
    """Every UTC day from first to last call is present with the right count."""
    got = [(d.date, d.count) for d in summary.calls_by_day]
    assert got == reference["by_day"]
    assert isinstance(got[0][0], date)


def test_calls_by_campaign(summary, reference) -> None:
    """Counts per campaign name match, including No campaign."""
    got = Counter()
    for group in summary.calls_by_campaign:
        got[group.label] += group.count
    assert got == reference["campaigns"]
    assert reference["campaigns"]["No campaign"] > 0
