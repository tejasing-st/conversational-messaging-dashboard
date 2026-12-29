"""Custom-question answers on the sample data vs the reference and the pages (spec 4 T017)."""

import pytest
import query_reference as ref
from sample_reference import as_ingestion_campaigns, as_ingestion_rows, read_sample

from analytics.agents import compute_agents_view
from analytics.metrics import compute_summary
from analytics.query import compute_query
from analytics.query_models import StructuredQuestion
from analytics.spend import compute_spend_view


@pytest.fixture(scope="module")
def data():
    """Sample data in the shapes Ingestion returns."""
    convs = [{"call_id": r["call_id"], "steps": r["steps"].split("|"),
              "objection_raised": r["objection_raised"] == "true", "transcript": r["transcript"]}
             for r in read_sample("conversations.csv")]
    agents = [{**a, "name": a["name"] or None} for a in read_sample("agents.csv")]
    return {"calls": as_ingestion_rows(read_sample("calls.csv")),
            "campaigns": as_ingestion_campaigns(read_sample("campaigns.csv")),
            "locations": read_sample("locations.csv"), "conversations": convs, "agents": agents}


@pytest.fixture(scope="module")
def rows():
    """Latest version of each sample call, as reference text rows."""
    return ref.latest(ref.read("calls.csv"))


def ask(data, **question):
    """Answer one question over the sample data."""
    return compute_query(StructuredQuestion(**question), data["calls"], data["campaigns"],
                         data["locations"], data["conversations"], data["agents"])


def figure(answer, label="All calls"):
    """The figure of one row."""
    return next(r.value for r in answer.rows if r.label == label)


def test_answer_rate_matches_reference_and_dashboard(data, rows) -> None:
    """Overall answer rate."""
    fig = figure(ask(data, metric="answer_rate"))
    value, top, bottom = ref.answer_rate(rows)
    assert (fig.value, fig.numerator, fig.denominator) == (value, top, bottom)
    assert fig.value == compute_summary(data["calls"], data["campaigns"]).answer_rate.value


def test_booking_rate_by_channel_matches_reference(data, rows) -> None:
    """Booking rate per channel, out of answered calls."""
    answer = ask(data, metric="booking_rate", group_by="channel")
    by_key = {r.key: r.value for r in answer.rows}
    for channel, group in ref.group(rows, "marketing_channel").items():
        value, top, bottom = ref.booking_rate(group)
        assert (by_key[channel].value, by_key[channel].numerator,
                by_key[channel].denominator) == (value, top, bottom)
    values = [r.value.value for r in answer.rows]
    assert values == sorted(values, reverse=True)


def test_booking_rate_by_agent_type_matches_reference_and_agents_page(data, rows) -> None:
    """Human vs AI booking rate."""
    answer = ask(data, metric="booking_rate", group_by="agent_type")
    expected = ref.booking_rate_by_agent_type(rows)
    view = compute_agents_view(data["calls"], data["conversations"], data["agents"],
                               data["locations"], "latest")
    groups = {g.label: g.booking_rate.value for g in view.groups}
    assert figure(answer, "Human").value == expected["human"][0] == groups["Human agents"]
    assert figure(answer, "AI").value == expected["ai"][0] == groups["AI agents"]


def test_non_lead_share_by_channel_matches_reference(data, rows) -> None:
    """Not qualified share of calls per channel."""
    by_key = {r.key: r.value for r in ask(data, metric="non_lead_share", group_by="channel").rows}
    for channel, group in ref.group(rows, "marketing_channel").items():
        assert by_key[channel].value == ref.non_lead_share_of_calls(group)[0]


def test_revenue_by_week_matches_reference(data, rows) -> None:
    """Revenue per Monday-start week."""
    got = {r.key: r.value.value for r in ask(data, metric="revenue", group_by="week").rows}
    expected = ref.revenue_by_week(rows)
    assert got.keys() == expected.keys()
    for week, amount in expected.items():
        assert got[week] == pytest.approx(amount)


def test_spend_and_cost_per_lead_match_reference_and_spend_page(data, rows) -> None:
    """Total spend and cost per lead by campaign."""
    view = compute_spend_view(data["calls"], data["campaigns"], data["locations"])
    assert figure(ask(data, metric="spend")).value == pytest.approx(ref.spend_total(rows))
    assert figure(ask(data, metric="spend")).value == view.totals.spend
    by_label = {r.label: r.value.value for r in ask(data, metric="cost_per_lead",
                                                    group_by="campaign").rows}
    for row in view.campaigns:
        assert by_label[row.label] == row.cost_per_lead.value


def test_good_share_by_agent_matches_agents_page(data) -> None:
    """Good share per agent, out of answered calls."""
    view = compute_agents_view(data["calls"], data["conversations"], data["agents"],
                               data["locations"], "latest")
    by_label = {r.label: r.value for r in ask(data, metric="good_share", group_by="agent").rows}
    for row in view.rows:
        if row.answered:
            assert by_label[row.label].value == row.good_share.value


def test_all_versions_mode_matches_dashboard(data) -> None:
    """Every-version answer rate equals the Dashboard in all-versions mode."""
    fig = figure(ask(data, metric="answer_rate", version_mode="all"))
    assert fig.value == compute_summary(data["calls"], data["campaigns"], "all").answer_rate.value
