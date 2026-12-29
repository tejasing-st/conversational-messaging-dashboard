"""Independent-calculation check of the Paths page over the sample data (T031, SC-201, SC-202)."""

import pytest
from agents_reference import paths_reference
from sample_reference import as_ingestion_rows, read_sample

from analytics.paths import compute_paths_view
from analytics.scoring import STEPS

CODES = {name: code for code, name in STEPS}


@pytest.fixture(scope="module")
def data():
    """Sample calls, conversations and agents in the shape Ingestion returns."""
    convs = [{"call_id": r["call_id"], "steps": r["steps"].split("|"),
              "objection_raised": r["objection_raised"] == "true", "transcript": r["transcript"]}
             for r in read_sample("conversations.csv")]
    agents = [{**a, "name": a["name"] or None} for a in read_sample("agents.csv")]
    return as_ingestion_rows(read_sample("calls.csv")), convs, agents


@pytest.mark.parametrize("mode", ["latest", "all"])
@pytest.mark.parametrize("agent_type", ["all", "human", "ai"])
def test_paths_match_reference(data, mode, agent_type) -> None:
    """Every path row, grouped row, step row and the overall rate match the independent count."""
    calls, convs, agents = data
    view = compute_paths_view(calls, convs, agents, mode, agent_type)
    ref = paths_reference(mode, agent_type)
    assert view.overall_booking_rate.numerator == ref["booked"]
    assert view.overall_booking_rate.denominator == ref["answered"]
    assert sum(r.answered for r in view.paths) == ref["answered"]

    own = {"|".join(CODES[n] for n in r.steps): (r.answered, r.bookings)
           for r in view.paths if r.kind == "path"}
    assert own == ref["paths"]
    grouped = {r.kind.value: (r.answered, r.bookings) for r in view.paths if r.kind != "path"}
    assert grouped.get("other_paths", (0, 0)) == ref["other"]
    assert grouped.get("no_conversation", (0, 0)) == ref["none"]

    rates = [r.booking_rate.value for r in view.paths if r.kind == "path"]
    assert rates == sorted(rates, reverse=True)
    for row in view.steps:
        (wc, wb), (oc, ob) = ref["steps"][CODES[row.step]]
        assert (row.with_step.denominator, row.with_step.numerator) == (wc, wb)
        assert (row.without_step.denominator, row.without_step.numerator) == (oc, ob)


def test_sample_has_paths_with_their_own_row(data) -> None:
    """The sample data gives several paths with at least 30 calls."""
    calls, convs, agents = data
    view = compute_paths_view(calls, convs, agents, "latest", "all")
    assert sum(r.kind == "path" for r in view.paths) >= 5
