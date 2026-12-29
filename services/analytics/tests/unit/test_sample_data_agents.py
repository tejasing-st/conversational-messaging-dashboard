"""Independent-calculation check of the Agents page over the sample data (T020, SC-201)."""

import pytest
from agents_reference import reference
from sample_reference import as_ingestion_rows, read_sample

from analytics.agents import compute_agents_view


def _conversations() -> list[dict]:
    """Sample conversations in the shape Ingestion returns."""
    return [{"call_id": r["call_id"], "steps": r["steps"].split("|"),
             "objection_raised": r["objection_raised"] == "true", "transcript": r["transcript"]}
            for r in read_sample("conversations.csv")]


@pytest.fixture(scope="module", params=["latest", "all"])
def mode(request) -> str:
    """Version modes checked against the reference."""
    return request.param


@pytest.fixture(scope="module")
def view(mode):
    """The Agents view for the sample data."""
    agents = [{**a, "name": a["name"] or None} for a in read_sample("agents.csv")]
    return compute_agents_view(as_ingestion_rows(read_sample("calls.csv")), _conversations(),
                               agents, read_sample("locations.csv"), mode)


def _check(rates, ref: dict) -> None:
    """Compare one group's or row's figures with reference tallies."""
    assert rates.answered == ref["answered"]
    pairs = [(rates.booking_rate, "booked"), (rates.lead_rate, "leads"),
             (rates.non_lead_share, "not_qualified"), (rates.good_share, "Good"),
             (rates.ok_share, "OK"), (rates.poor_share, "Poor"),
             (rates.no_conversation_share, "none")]
    for figure, key in pairs:
        assert figure.numerator == ref[key], key
        assert figure.denominator == ref["answered"]
        assert figure.confidence.missing_outcome == ref["missing"]


def test_groups_match_reference(view, mode) -> None:
    """Human and AI group figures match the independent count; no Type unknown in the sample."""
    ref = reference(mode)
    assert [g.label for g in view.groups] == ["Human agents", "AI agents"]
    assert ref["groups"]["Type unknown"]["answered"] == 0
    for group in view.groups:
        _check(group, ref["groups"][group.label])
    assert sum(g.answered for g in view.groups) == sum(
        t["answered"] for t in ref["groups"].values())


def test_every_agent_row_matches_reference(view, mode) -> None:
    """Every agent row matches the independent count; 32 agents, 4 of them AI."""
    ref = reference(mode)["agents"]
    assert len(view.rows) == 32
    assert sum(r.type_label == "AI" for r in view.rows) == 4
    for row in view.rows:
        _check(row, ref[row.agent_id])
        assert len(row.locations) == 1
