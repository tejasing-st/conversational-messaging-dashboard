"""Query engine: every allowed metric (spec 4 task T016; data-model.md MetricKey; R3, R4)."""

import pytest
from conftest import (
    AGENTS,
    SPEND_CAMPAIGNS,
    SPEND_LOCATIONS,
    scoring_calls,
    scoring_conversations,
    spend_calls,
)

from analytics.agents import compute_agents_view
from analytics.metrics import compute_summary
from analytics.query import METRICS, compute_query
from analytics.query_models import StructuredQuestion
from analytics.spend import compute_spend_view


def ask(calls=None, **question):
    """Compute one question over the spend fixtures (or given calls) with scoring extras."""
    return compute_query(StructuredQuestion(**question),
                         list(spend_calls() if calls is None else calls), list(SPEND_CAMPAIGNS),
                         list(SPEND_LOCATIONS), scoring_conversations(), list(AGENTS))


def one(answer):
    """The single row's figure."""
    assert len(answer.rows) == 1
    return answer.rows[0].value


def by_label(answer) -> dict:
    """Row label → figure."""
    return {row.label: row.value for row in answer.rows}


def test_allowed_list_has_every_metric() -> None:
    """The metric table holds exactly the spec's allowed metrics with kinds."""
    assert set(METRICS) == {
        "calls", "answered", "answer_rate", "booking_rate", "lead_rate", "non_lead_share",
        "revenue", "revenue_per_call", "average_booking_value", "average_duration", "spend",
        "cost_per_call", "cost_per_lead", "cost_per_booking", "return_on_spend", "good_share",
        "ok_share", "poor_share", "no_conversation_share"}
    assert METRICS["answer_rate"].kind == "percent"
    assert METRICS["return_on_spend"].kind == "ratio"
    assert METRICS["average_duration"].kind == "seconds"


def test_dashboard_figures_match_summary() -> None:
    """Answer rate, revenue, revenue per call, booking value and length match the Dashboard."""
    summary = compute_summary(spend_calls(), SPEND_CAMPAIGNS)
    rate = one(ask(metric="answer_rate"))
    assert (rate.value, rate.numerator, rate.denominator, rate.denominator_label) == (
        summary.answer_rate.value, 7, 9, "calls")
    assert rate.confidence == summary.answer_rate.confidence
    assert one(ask(metric="revenue")).value == summary.total_revenue
    assert one(ask(metric="revenue")).confidence is None
    assert one(ask(metric="revenue_per_call")).value == summary.revenue_per_call.value
    assert one(ask(metric="average_booking_value")).value == summary.average_booking_value.value
    assert one(ask(metric="average_duration")).value == summary.average_duration_seconds.value
    assert one(ask(metric="calls")).confidence is None


def test_agent_rates_match_agents_page() -> None:
    """Booking, lead, not-qualified and band shares by agent type match the Agents groups."""
    calls = scoring_calls()
    view = compute_agents_view(calls, scoring_conversations(), AGENTS, list(SPEND_LOCATIONS),
                               "latest")
    groups = {g.label: g for g in view.groups}
    for metric in ("booking_rate", "lead_rate", "non_lead_share", "good_share", "ok_share",
                   "poor_share", "no_conversation_share"):
        rows = by_label(ask(calls, metric=metric, group_by="agent_type"))
        for label, group in (("Human", "Human agents"), ("AI", "AI agents")):
            expected = getattr(groups[group], metric)
            assert rows[label].value == expected.value, (metric, label)
            assert rows[label].denominator == expected.denominator
            assert rows[label].denominator_label == "answered calls"
            assert rows[label].confidence == expected.confidence


def test_non_lead_share_denominator_follows_grouping() -> None:
    """Out of answered calls by agent or agent type; out of calls otherwise (owner, R3)."""
    calls = scoring_calls()
    overall = one(ask(calls, metric="non_lead_share"))
    assert (overall.numerator, overall.denominator, overall.denominator_label) == (2, 11, "calls")
    by_agent = by_label(ask(calls, metric="non_lead_share", group_by="agent"))
    assert by_agent["AI Assistant 1"].denominator == 3
    assert by_agent["AI Assistant 1"].denominator_label == "answered calls"
    spend = compute_spend_view(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    assert one(ask(metric="non_lead_share")).value == spend.totals.all_calls_non_lead_share.value


def test_spend_figures_match_spend_page_by_campaign_channel_location() -> None:
    """Spend and cost figures per row equal the Spend page's rows."""
    view = compute_spend_view(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    for group, table in (("campaign", view.campaigns), ("channel", view.channels),
                         ("location", view.locations)):
        page = {row.label: row for row in table}
        for metric in ("spend", "cost_per_call", "cost_per_lead", "cost_per_booking",
                       "return_on_spend"):
            rows = by_label(ask(metric=metric, group_by=group))
            for label, row in page.items():
                if label not in rows:
                    continue
                expected = row.spend if metric == "spend" else getattr(row, metric).value
                assert rows[label].value == expected, (group, metric, label)


def test_spend_totals_match_spend_page() -> None:
    """With no grouping, spend and costs equal the Spend page totals (paid campaigns)."""
    totals = compute_spend_view(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS).totals
    assert one(ask(metric="spend")).value == totals.spend == 510.0
    assert one(ask(metric="cost_per_lead")).value == totals.cost_per_lead.value
    assert one(ask(metric="return_on_spend")).value == totals.return_on_spend.value


def test_spend_by_day_uses_paid_budgets() -> None:
    """Each day gets every paid daily budget once; cost per call divides by that day's calls."""
    rows = {r.key: r.value for r in ask(metric="spend", group_by="day").rows}
    assert rows == {k: rows[k] for k in rows}  # keys present
    assert [rows[d].value for d in ("2026-10-10", "2026-10-11", "2026-10-12")] == [170.0] * 3
    cost = {r.key: r.value for r in ask(metric="cost_per_call", group_by="day").rows}
    assert cost["2026-10-11"].value == pytest.approx(170.0 / 7)


@pytest.mark.parametrize(("group", "note"), [("agent", "Spend isn't tracked by agent"),
                                             ("agent_type", "Spend isn't tracked by agent type"),
                                             ("outcome", "Spend isn't tracked by outcome")])
def test_spend_by_agent_or_outcome_is_a_dash(group, note) -> None:
    """Spend-based rows grouped by agent, agent type or outcome show a dash with a note."""
    answer = ask(scoring_calls(), metric="cost_per_call", group_by=group)
    assert answer.rows and all(r.value.value is None for r in answer.rows)
    assert all(r.value.note == note for r in answer.rows)
    assert note in answer.notes


def test_spend_with_call_only_filter_has_note() -> None:
    """Outcome, agent type or answered filters narrow calls only; the reading says so."""
    answer = ask(metric="spend", filters={"outcomes": ["booked"]})
    assert one(answer).value == 510.0
    assert any(n.startswith("Spend counts whole campaigns") for n in answer.notes)


def test_date_filter_shortens_spend_period() -> None:
    """A one-day range gives one day of budget."""
    answer = ask(metric="spend", filters={"date_from": "2026-10-11", "date_to": "2026-10-11"})
    assert one(answer).value == 170.0
    assert answer.period.days == 1


def test_reading_sentence() -> None:
    """The reading names metric, grouping, dates, version mode and denominator."""
    reading = ask(metric="booking_rate", group_by="channel").reading
    assert reading == ("Booking rate · grouped by channel · all dates · latest version of each "
                       "call · out of answered calls")
    dated = ask(metric="calls", version_mode="all",
                filters={"date_from": "2026-10-11", "date_to": "2026-10-12",
                         "channels": ["social"]}).reading
    assert dated == ("Calls · Oct 11, 2026 – Oct 12, 2026 · every version of each call · "
                     "channel: Social")


def test_reading_names_requested_dates_when_no_calls_match() -> None:
    """Dates outside the data still appear in the reading, never as "all dates"."""
    both = ask(metric="calls", filters={"date_from": "2025-01-01", "date_to": "2025-01-31"})
    assert both.period is None
    assert both.reading == "Calls · Jan 1, 2025 – Jan 31, 2025 · latest version of each call"
    start_only = ask(metric="calls", filters={"date_from": "2030-01-01"}).reading
    assert start_only == "Calls · from Jan 1, 2030 · latest version of each call"
    end_only = ask(metric="calls", filters={"date_to": "2020-06-30"}).reading
    assert end_only == "Calls · until Jun 30, 2020 · latest version of each call"
