"""Unit tests for the Agents view (spec 3 task T019; FR-207 to FR-209, data-model.md)."""

import pytest
from conftest import AGENTS, SCORING_EXPECTED, make_call, scoring_calls, scoring_conversations

from analytics.agents import AGENTS_FILE_NOTE, compute_agents_view
from analytics.metrics import latest_versions
from analytics.models import VersionMode

LOCATIONS = [{"location_id": "loc_01", "name": "Northside", "timezone": "America/New_York"}]


@pytest.fixture
def view():
    """Agents view for the spec 3 fixtures, latest versions."""
    return compute_agents_view(scoring_calls(), scoring_conversations(), AGENTS, LOCATIONS,
                               VersionMode.latest)


def _group(view, label):
    """Find a group summary by label."""
    return next(g for g in view.groups if g.label == label)


@pytest.mark.parametrize(("label", "key"), [
    ("Human agents", "human"), ("AI agents", "ai"), ("Type unknown", "unknown"),
])
def test_group_counts_and_rates(view, label, key) -> None:
    """Each group's rates are over its answered calls, with numerator and denominator."""
    exp = SCORING_EXPECTED[key]
    group = _group(view, label)
    assert group.agents == exp["agents"]
    assert group.answered == exp["answered"]
    checks = [
        (group.booking_rate, exp["booked"]), (group.lead_rate, exp["leads"]),
        (group.non_lead_share, exp["not_qualified"]), (group.good_share, exp["good"]),
        (group.ok_share, exp["ok"]), (group.poor_share, exp["poor"]),
        (group.no_conversation_share, exp["no_conversation"]),
    ]
    for figure, numerator in checks:
        assert figure.numerator == numerator
        assert figure.denominator == exp["answered"]
        assert figure.denominator_label == "answered calls"
        assert figure.value == pytest.approx(numerator / exp["answered"])
        assert figure.confidence.calls == exp["answered"]
        assert figure.confidence.missing_outcome == exp["missing_outcome"]


def test_group_order(view) -> None:
    """Groups are Human, AI, then Type unknown."""
    assert [g.label for g in view.groups] == ["Human agents", "AI agents", "Type unknown"]


def test_no_type_unknown_group_when_all_typed() -> None:
    """The Type unknown group appears only when an untyped agent exists."""
    calls = [c for c in scoring_calls() if c["agent_id"] != "agt_x"]
    view = compute_agents_view(calls, scoring_conversations(), AGENTS, LOCATIONS,
                               VersionMode.latest)
    assert [g.label for g in view.groups] == ["Human agents", "AI agents"]


def test_rows_sorted_and_labelled(view) -> None:
    """Rows sort by answered calls high to low, then label; a missing name shows the ID."""
    labels = [(r.label, r.type_label, r.answered) for r in view.rows]
    assert labels == [
        ("agt_h2", "Human", 3),
        ("AI Assistant 1", "AI", 3),
        ("Dana Ruiz", "Human", 2),
        ("agt_x", "Type unknown", 1),
    ]
    assert view.rows[0].locations == ["Northside"]
    assert view.rows[0].booking_rate.numerator == 1
    assert view.rows[0].booking_rate.denominator == 3


def test_listed_agent_without_calls_shows_zero() -> None:
    """An agent in the agents file with no calls is listed with 0 and dashes."""
    agents = AGENTS + [{"agent_id": "agt_new", "name": "New Hire", "type": "human"}]
    view = compute_agents_view(scoring_calls(), scoring_conversations(), agents, LOCATIONS,
                               VersionMode.latest)
    row = next(r for r in view.rows if r.agent_id == "agt_new")
    assert row.answered == 0
    assert row.booking_rate.value is None
    assert row.booking_rate.confidence is None
    assert row.locations == []
    assert view.rows[-1].agent_id == "agt_new"
    assert _group(view, "Human agents").agents == 3


def test_agents_file_not_loaded() -> None:
    """Without an agents file every agent is Type unknown and a note explains why."""
    view = compute_agents_view(scoring_calls(), scoring_conversations(), [], LOCATIONS,
                               VersionMode.latest)
    assert view.agents_file_loaded is False
    assert view.note == AGENTS_FILE_NOTE
    assert {r.type_label for r in view.rows} == {"Type unknown"}
    unknown = _group(view, "Type unknown")
    assert unknown.answered == SCORING_EXPECTED["all"]["answered"]
    assert _group(view, "Human agents").booking_rate.value is None


def test_all_versions_counts_every_answered_version() -> None:
    """All-versions mode counts h3's older booked version too."""
    view = compute_agents_view(scoring_calls(), scoring_conversations(), AGENTS, LOCATIONS,
                               VersionMode.all)
    human = _group(view, "Human agents")
    assert human.answered == 6
    assert human.booking_rate.numerator == 3


def test_unknown_location_name() -> None:
    """A location missing from the locations file shows as Unknown location."""
    calls = [make_call("z1", agent_id="agt_h1", location_id="loc_gone")]
    view = compute_agents_view(calls, [], AGENTS, LOCATIONS, VersionMode.latest)
    row = next(r for r in view.rows if r.agent_id == "agt_h1")
    assert row.locations == ["Unknown location"]


def test_empty_state() -> None:
    """No calls → has_data false with a plain message."""
    view = compute_agents_view([], [], AGENTS, LOCATIONS, VersionMode.latest)
    assert view.has_data is False
    assert view.empty_message
    assert view.rows == [] and view.groups == []


def test_answered_call_with_no_agent_is_counted() -> None:
    """An answered call with no agent_id joins Type unknown and a "No agent recorded" row (FR-232).

    No call is dropped from a denominator, so table rows add up to all answered calls (SC-202)
    and the group totals match the Scoring page.
    """
    calls = [c for c in scoring_calls() if c["agent_id"] != "agt_x"]
    calls.append(make_call("c_noagent", agent_id=None, outcome="not_qualified", revenue_usd=None))
    view = compute_agents_view(calls, scoring_conversations(), AGENTS, LOCATIONS,
                               VersionMode.latest)
    unknown = _group(view, "Type unknown")
    assert (unknown.answered, unknown.agents) == (1, 0)
    assert unknown.non_lead_share.numerator == 1
    row = next(r for r in view.rows if r.label == "No agent recorded")
    assert (row.type_label, row.answered) == ("Type unknown", 1)
    assert sum(r.answered for r in view.rows) == sum(g.answered for g in view.groups)
    assert sum(g.answered for g in view.groups) == sum(
        c["answered"] for c in latest_versions(calls))
