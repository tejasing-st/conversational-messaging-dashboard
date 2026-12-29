"""Independent-calculation check of the Scoring page over the sample data (T040, SC-201)."""

import pytest
from agents_reference import scoring_reference
from sample_reference import as_ingestion_rows, read_sample

from analytics.scoring import compute_scoring_view, judge_sample


@pytest.fixture(scope="module")
def data():
    """Sample calls, conversations and agents in the shape Ingestion returns."""
    convs = [{"call_id": r["call_id"], "steps": r["steps"].split("|"),
              "objection_raised": r["objection_raised"] == "true", "transcript": r["transcript"]}
             for r in read_sample("conversations.csv")]
    agents = [{**a, "name": a["name"] or None} for a in read_sample("agents.csv")]
    return as_ingestion_rows(read_sample("calls.csv")), convs, agents


@pytest.mark.parametrize("mode", ["latest", "all"])
def test_band_summaries_match_reference(data, mode) -> None:
    """All agents, Human and AI band counts and the Not answered count match the reference."""
    calls, convs, agents = data
    view = compute_scoring_view(calls, convs, agents, mode, None)
    ref = scoring_reference(mode)
    labels = {"All agents": "all", "Human agents": "Human agents", "AI agents": "AI agents"}
    assert [s.label for s in view.summaries] == list(labels)
    for summary in view.summaries:
        exp = ref[labels[summary.label]]
        assert summary.answered == exp["answered"]
        assert (summary.good.numerator, summary.ok.numerator, summary.poor.numerator,
                summary.no_conversation.numerator) == (exp["Good"], exp["OK"], exp["Poor"],
                                                       exp["none"])
    assert view.summaries[0].not_answered == ref["not_answered"]


def test_sample_judge_sample_is_balanced_with_ai_calls(data) -> None:
    """The sample data gives 100 calls, 34/33/33 by band and at least 20 AI-agent calls."""
    calls, convs, agents = data
    sample = judge_sample(calls, convs, agents)
    assert len(sample) == 100
    assert [sum(s.rule_band == b for s in sample) for b in ("Good", "OK", "Poor")] == [34, 33, 33]
    assert sum(s.agent_type == "ai" for s in sample) >= 20
