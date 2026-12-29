"""Query engine: filters, grouping, sort and limit (spec 4 task T015; data-model.md)."""

import pytest
from conftest import AGENTS, SPEND_CAMPAIGNS, SPEND_LOCATIONS, scoring_calls, scoring_conversations, spend_calls
from pydantic import ValidationError

from analytics.query import QueryError, compute_query
from analytics.query_models import StructuredQuestion


def ask(calls=None, campaigns=SPEND_CAMPAIGNS, conversations=(), agents=(), **question):
    """Compute one structured question over the spend fixtures by default."""
    q = StructuredQuestion(**question)
    return compute_query(q, list(spend_calls() if calls is None else calls), list(campaigns),
                         list(SPEND_LOCATIONS), list(conversations), list(agents))


def values(answer) -> dict[str, float | None]:
    """Row label → value."""
    return {row.label: row.value.value for row in answer.rows}


def test_no_grouping_gives_one_all_calls_row() -> None:
    """group_by none gives a single "All calls" row."""
    answer = ask(metric="calls")
    assert [(r.label, r.value.value) for r in answer.rows] == [("All calls", 9)]
    assert answer.has_rows


@pytest.mark.parametrize(("filters", "expected"), [
    ({"campaigns": ["cmp_paid"]}, 4),
    ({"campaigns": ["none"]}, 1),
    ({"campaigns": ["cmp_paid", "cmp_social"]}, 6),
    ({"channels": ["social"]}, 2),
    ({"locations": ["loc_b"]}, 4),
    ({"answered": False}, 2),
    ({"answered": True}, 7),
    ({"outcomes": ["booked", "qualified_lead"]}, 3),
    ({"channels": ["paid_search"], "locations": ["loc_b"]}, 2),
    ({"date_from": "2026-10-11", "date_to": "2026-10-11"}, 7),
    ({"date_from": "2026-10-12"}, 1),
])
def test_filters_or_within_and_across(filters, expected) -> None:
    """Lists OR within a field; fields AND together; dates are inclusive UTC start dates."""
    assert ask(metric="calls", filters=filters).rows[0].value.value == expected


def test_unknown_outcome_and_agent_type_filters() -> None:
    """outcomes "unknown" means no outcome; agent types use the agents file."""
    calls, convs = scoring_calls(), scoring_conversations()
    assert ask(calls, conversations=convs, agents=AGENTS, metric="calls",
               filters={"outcomes": ["unknown"]}).rows[0].value.value == 1
    assert ask(calls, conversations=convs, agents=AGENTS, metric="calls",
               filters={"agent_types": ["ai"]}).rows[0].value.value == 3
    assert ask(calls, conversations=convs, agents=AGENTS, metric="calls",
               filters={"agent_types": ["unknown"]}).rows[0].value.value == 1


def test_version_mode() -> None:
    """latest keeps one version per call; all counts every version."""
    calls = scoring_calls()
    assert ask(calls, metric="calls").rows[0].value.value == 11
    assert ask(calls, metric="calls", version_mode="all").rows[0].value.value == 12


def test_groupings_and_labels() -> None:
    """Each grouping labels its rows the way the other pages do."""
    assert values(ask(metric="calls", group_by="channel")) == {"Paid search": 5, "Social": 2,
                                                               "Organic": 2}
    assert values(ask(metric="calls", group_by="location")) == {"Austin": 5, "Boise": 4}
    assert values(ask(metric="calls", group_by="campaign")) == {
        "Paid Search": 4, "Social Ads": 2, "Organic Site": 1, "No campaign": 1,
        "Unknown campaign": 1}
    by_outcome = values(ask(metric="calls", group_by="outcome"))
    assert by_outcome["Not qualified"] == 4 and by_outcome["Missed"] == 1
    calls = scoring_calls()
    by_agent = values(ask(calls, agents=AGENTS, metric="calls", group_by="agent"))
    assert by_agent["Dana Ruiz"] == 2 and by_agent["agt_h2"] == 3 and by_agent["No agent"] == 2
    by_type = values(ask(calls, agents=AGENTS, metric="calls", group_by="agent_type"))
    assert by_type == {"Human": 5, "AI": 3, "Type unknown": 1, "No agent": 2}


def test_day_and_week_sort_by_date() -> None:
    """Day rows run oldest first whatever the sort; weeks start on Monday."""
    days = ask(metric="calls", group_by="day", sort="highest")
    assert [r.key for r in days.rows] == ["2026-10-10", "2026-10-11", "2026-10-12"]
    assert [r.value.value for r in days.rows] == [1, 7, 1]
    weeks = ask(metric="calls", group_by="week")
    assert [(r.key, r.value.value) for r in weeks.rows] == [("2026-10-05", 8), ("2026-10-12", 1)]


def test_sort_and_limit() -> None:
    """highest / lowest order other groupings; limit keeps the top N."""
    answer = ask(metric="calls", group_by="channel", sort="lowest", limit=2)
    assert [r.value.value for r in answer.rows] == [2, 2]
    top = ask(metric="calls", group_by="channel", limit=1)
    assert [r.label for r in top.rows] == ["Paid search"]


@pytest.mark.parametrize("limit", [0, 51])
def test_limit_out_of_range_is_rejected(limit) -> None:
    """limit must be 1 to 50."""
    with pytest.raises(ValidationError):
        StructuredQuestion(metric="calls", limit=limit)


def test_unknown_metric_or_grouping_is_rejected() -> None:
    """Metric and grouping must come from the allowed list."""
    with pytest.raises(ValidationError):
        StructuredQuestion(metric="happiness")
    with pytest.raises(ValidationError):
        StructuredQuestion(metric="calls", group_by="caller")


def test_unknown_filter_key_names_the_field() -> None:
    """A filter key that isn't in the data is refused, naming the field."""
    with pytest.raises(QueryError) as err:
        ask(metric="calls", filters={"campaigns": ["cmp_nope"]})
    assert err.value.field == "campaigns"


def test_no_matching_calls_names_data_range() -> None:
    """Dates outside the data give no rows and say what the data covers."""
    answer = ask(metric="calls", filters={"date_from": "2027-01-01"})
    assert answer.has_rows is False and answer.rows == []
    assert answer.empty_message == ("No calls match this question. "
                                    "The data covers Oct 10, 2026 – Oct 12, 2026.")
    assert (answer.data_range.start.isoformat(), answer.data_range.end.isoformat()) == (
        "2026-10-10", "2026-10-12")
