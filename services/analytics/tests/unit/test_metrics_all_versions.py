"""Tests that every metric counts all call versions in "all" mode (T055, SC-002, SC-003).

Includes an independent-calculation check over sample-data/*.csv using tests/sample_reference.py,
which imports nothing from the analytics package.
"""

from collections import Counter

import pytest

from analytics.metrics import compute_summary
from analytics.models import VersionMode
from conftest import CAMPAIGNS, make_call
from sample_reference import (
    OUTCOME_ORDER,
    as_ingestion_campaigns,
    as_ingestion_rows,
    read_sample,
    reference_numbers,
)


@pytest.fixture
def two_versions() -> list[dict]:
    """One call with two versions plus one single-version call."""
    return [
        make_call("c_1", updated_at="2026-10-12T00:00:00Z", outcome=None, revenue_usd=None,
                  answered=False, duration_seconds=30, campaign_id=None),
        make_call("c_1", updated_at="2026-10-14T00:00:00Z", outcome="booked", revenue_usd=100.0,
                  answered=True, duration_seconds=30, campaign_id=None),
        make_call("c_2", outcome="missed", revenue_usd=None, answered=False,
                  duration_seconds=90, started_at="2026-10-13T08:00:00Z"),
    ]


def test_all_mode_counts_every_version(two_versions) -> None:
    """Every version counts: 3 rows, not 2 calls."""
    summary = compute_summary(two_versions, CAMPAIGNS, VersionMode.all)
    assert summary.version_mode == "all"
    assert summary.total_calls == 3


def test_all_mode_metrics_use_every_version(two_versions) -> None:
    """Rates, shares, revenue, duration, days and campaigns all include earlier versions."""
    summary = compute_summary(two_versions, CAMPAIGNS, VersionMode.all)
    assert summary.answer_rate.value == pytest.approx(1 / 3)
    assert summary.answer_rate.denominator == 3
    counts = {b.label: b.count for b in summary.outcome_breakdown}
    assert counts["Booked"] == 1
    assert counts["Missed"] == 1
    assert counts["Unknown / not yet classified"] == 1
    assert summary.total_revenue == 100.0
    assert summary.revenue_per_call.value == pytest.approx(100 / 3)
    assert summary.average_booking_value.value == pytest.approx(100.0)
    assert summary.average_duration_seconds.value == pytest.approx(50.0)
    assert [d.count for d in summary.calls_by_day] == [2, 1]
    assert {g.label: g.count for g in summary.calls_by_campaign} == {
        "Search - Brand": 1, "No campaign": 2,
    }


def test_latest_and_all_differ_only_by_versions(two_versions) -> None:
    """Latest mode on the same data counts 2 calls."""
    assert compute_summary(two_versions, CAMPAIGNS, VersionMode.latest).total_calls == 2


# --- independent check over the sample data -------------------------------------------


@pytest.fixture(scope="module")
def raw() -> tuple[list[dict], list[dict]]:
    """Rows of the sample calls and campaigns files."""
    return read_sample("calls.csv"), read_sample("campaigns.csv")


@pytest.fixture(scope="module")
def reference(raw) -> dict:
    """Reference numbers computed independently from the CSV rows (all mode)."""
    return reference_numbers(*raw, mode="all")


@pytest.fixture(scope="module")
def summary(raw):
    """The dashboard summary for the sample data in all mode."""
    calls, campaigns = raw
    return compute_summary(as_ingestion_rows(calls), as_ingestion_campaigns(campaigns),
                           VersionMode.all)


def test_sample_total_is_5411(summary, reference) -> None:
    """All mode counts all 5,411 rows of the sample data (SC-003)."""
    assert reference["total"] == 5411
    assert summary.total_calls == 5411


def test_sample_metrics_match_reference(summary, reference) -> None:
    """Every metric in all mode matches the independent calculation (SC-002)."""
    total = reference["total"]
    assert summary.answer_rate.value == pytest.approx(reference["answered"] / total)
    assert summary.booking_rate.value == pytest.approx(
        reference["booked_answered"] / reference["answered"])
    expected = [(label, reference["outcomes"].get(code, 0)) for code, label in OUTCOME_ORDER]
    assert [(b.label, b.count) for b in summary.outcome_breakdown] == expected
    assert summary.total_revenue == pytest.approx(reference["revenue"], abs=0.01)
    assert summary.revenue_per_call.value == pytest.approx(reference["revenue"] / total)
    assert summary.average_booking_value.value == pytest.approx(
        reference["revenue"] / reference["booked"]
    )
    assert summary.average_duration_seconds.value == pytest.approx(reference["seconds"] / total)
    assert [(d.date, d.count) for d in summary.calls_by_day] == reference["by_day"]
    got: Counter = Counter()
    for group in summary.calls_by_campaign:
        got[group.label] += group.count
    assert got == reference["campaigns"]
