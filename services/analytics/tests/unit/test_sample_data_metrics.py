"""Independent-calculation check of every metric over the sample data, latest mode (T044, SC-002).

Reference numbers come from tests/sample_reference.py, which reads sample-data/*.csv directly
and imports nothing from the analytics package. Only the final comparison calls
compute_summary (fed with the same rows as Ingestion would return them).
"""

from collections import Counter
from datetime import date

import pytest

from sample_reference import (
    OUTCOME_ORDER,
    as_ingestion_campaigns,
    as_ingestion_rows,
    read_sample,
    reference_numbers,
)


@pytest.fixture(scope="module")
def raw() -> tuple[list[dict], list[dict]]:
    """Rows of the sample calls and campaigns files."""
    return read_sample("calls.csv"), read_sample("campaigns.csv")


@pytest.fixture(scope="module")
def reference(raw) -> dict:
    """Reference numbers computed independently from the CSV rows (latest mode)."""
    return reference_numbers(*raw, mode="latest")


@pytest.fixture(scope="module")
def summary(raw):
    """The dashboard summary for the sample data in latest mode."""
    from analytics.metrics import compute_summary

    calls, campaigns = raw
    return compute_summary(as_ingestion_rows(calls), as_ingestion_campaigns(campaigns))


def test_total_calls_is_5000(summary, reference) -> None:
    """Latest mode counts each of the 5,000 calls once (SC-003)."""
    assert reference["total"] == 5000
    assert summary.total_calls == reference["total"]


def test_answer_rate(summary, reference) -> None:
    """Answer rate matches answered ÷ total."""
    assert summary.answer_rate.value == pytest.approx(reference["answered"] / reference["total"])
    assert summary.answer_rate.numerator == reference["answered"]


def test_booking_rate(summary, reference) -> None:
    """Booking rate = booked ÷ answered calls: 30.5% (1,204 of 3,945), as on Agents (FR-012a)."""
    rate = summary.booking_rate
    assert (rate.numerator, rate.denominator) == (reference["booked_answered"], reference["answered"])
    assert (rate.numerator, rate.denominator) == (1204, 3945)
    assert rate.value == pytest.approx(1204 / 3945)
    assert rate.denominator_label == "answered calls"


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
    got: Counter = Counter()
    for group in summary.calls_by_campaign:
        got[group.label] += group.count
    assert got == reference["campaigns"]
    assert reference["campaigns"]["No campaign"] > 0
