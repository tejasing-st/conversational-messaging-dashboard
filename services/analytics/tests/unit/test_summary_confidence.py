"""Confidence badges on the dashboard summary (spec 3 T056; FR-204, FR-225, FR-228, SC-208).

Every rate and share carries a confidence that matches the calls behind it and how many of
those calls have an empty outcome. Values stay exactly as spec 1 computed them, and nothing on
the summary or spend views changes when conversations and agents files are uploaded.
"""

import httpx
import respx
from fastapi.testclient import TestClient

from analytics.confidence import confidence
from analytics.main import create_app
from analytics.metrics import compute_summary
from conftest import (AGENTS, CAMPAIGNS, SPEND_CAMPAIGNS, SPEND_LOCATIONS, make_call,
                      scoring_conversations, spend_calls)

INGESTION = "http://ingestion.test"


def _calls() -> list[dict]:
    """Five calls: 2 booked, 1 qualified lead, 1 missed, 1 with an empty outcome."""
    return [
        make_call("c1"),
        make_call("c2", revenue_usd=100.0),
        make_call("c3", outcome="qualified_lead", revenue_usd=None),
        make_call("c4", outcome="missed", answered=False, revenue_usd=None),
        make_call("c5", outcome=None, revenue_usd=None),
    ]


def test_call_based_rates_carry_confidence_for_all_calls() -> None:
    """Answer rate, revenue per call and average duration use all 5 calls, 1 missing."""
    summary = compute_summary(_calls(), CAMPAIGNS)
    expected = confidence(5, 1)
    for metric in (summary.answer_rate, summary.revenue_per_call,
                   summary.average_duration_seconds):
        assert metric.confidence == expected
    assert expected.reason == "Low: based on 5 calls"


def test_average_booking_value_uses_booked_calls() -> None:
    """Average booking value is divided by booked calls, so its badge counts only those."""
    summary = compute_summary(_calls(), CAMPAIGNS)
    assert summary.average_booking_value.confidence == confidence(2, 0)


def test_booking_rate_uses_answered_calls() -> None:
    """Booking rate is divided by answered calls (4 here, 1 with no outcome), so its badge counts those."""
    summary = compute_summary(_calls(), CAMPAIGNS)
    assert summary.booking_rate.confidence == confidence(4, 1)


def test_shares_carry_confidence_for_their_denominator() -> None:
    """Every outcome and campaign share is divided by all calls."""
    summary = compute_summary(_calls(), CAMPAIGNS)
    expected = confidence(5, 1)
    for item in summary.outcome_breakdown + summary.calls_by_campaign:
        assert item.confidence == expected


def test_empty_rates_have_no_confidence() -> None:
    """A rate with nothing to divide by shows "—" and has no badge."""
    summary = compute_summary([make_call("c1", outcome="missed", answered=False,
                                         revenue_usd=None)], CAMPAIGNS)
    assert summary.average_booking_value.value is None
    assert summary.average_booking_value.confidence is None
    assert summary.booking_rate.value is None
    assert summary.booking_rate.confidence is None
    empty = compute_summary([], CAMPAIGNS)
    assert empty.answer_rate.confidence is None


def test_values_are_unchanged() -> None:
    """Confidence is added beside the values; the values match spec 1 exactly."""
    summary = compute_summary(_calls(), CAMPAIGNS)
    assert summary.answer_rate.value == 4 / 5
    assert summary.revenue_per_call.value == 300.0 / 5
    assert summary.average_booking_value.value == 300.0 / 2
    assert [item.count for item in summary.outcome_breakdown][:3] == [2, 1, 0]


def _mock(with_spec3_files: bool) -> None:
    """Point the fake Ingestion at the spend fixtures, with or without spec 3 files.

    Args:
        with_spec3_files: True to also return conversations and agents.
    """
    respx.get(f"{INGESTION}/call-versions").mock(
        return_value=httpx.Response(200, json=spend_calls()))
    respx.get(f"{INGESTION}/campaigns").mock(
        return_value=httpx.Response(200, json=SPEND_CAMPAIGNS))
    respx.get(f"{INGESTION}/locations").mock(
        return_value=httpx.Response(200, json=SPEND_LOCATIONS))
    respx.get(f"{INGESTION}/conversations").mock(return_value=httpx.Response(
        200, json=scoring_conversations() if with_spec3_files else []))
    respx.get(f"{INGESTION}/agents").mock(return_value=httpx.Response(
        200, json=AGENTS if with_spec3_files else []))


def _fetch(with_spec3_files: bool) -> tuple[dict, dict]:
    """Return the summary and spend responses for one upload state."""
    with respx.mock:
        _mock(with_spec3_files)
        client = TestClient(create_app(ingestion_url=INGESTION))
        summary = client.get("/metrics/summary").json()
        spend = client.get("/metrics/spend").json()
    return summary, spend


def test_summary_and_spend_unchanged_by_conversations_and_agents() -> None:
    """Uploading conversations and agents files changes nothing on summary or spend (SC-208)."""
    assert _fetch(False) == _fetch(True)
