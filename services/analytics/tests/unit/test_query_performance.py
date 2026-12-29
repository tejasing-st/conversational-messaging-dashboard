"""Speed check for custom questions over the sample data (spec 4 task T062; SC-302).

The answer target is 2 seconds end to end; the calculation alone must take under 0.5 s for
every grouping so the Ingestion fetch, the gateway hop and drawing fit in the rest.
"""

import time

import pytest
from sample_reference import as_ingestion_campaigns, as_ingestion_rows, read_sample

from analytics.query import compute_query
from analytics.query_models import GroupKey, StructuredQuestion

LIMIT_SECONDS = 0.5


@pytest.fixture(scope="module")
def data():
    """Sample data in the shapes Ingestion returns."""
    convs = [{"call_id": r["call_id"], "steps": r["steps"].split("|"),
              "objection_raised": r["objection_raised"] == "true", "transcript": r["transcript"]}
             for r in read_sample("conversations.csv")]
    agents = [{**a, "name": a["name"] or None} for a in read_sample("agents.csv")]
    return (as_ingestion_rows(read_sample("calls.csv")),
            as_ingestion_campaigns(read_sample("campaigns.csv")),
            read_sample("locations.csv"), convs, agents)


@pytest.mark.parametrize("group", list(GroupKey))
@pytest.mark.parametrize("metric", ["good_share", "cost_per_lead"])
def test_each_grouping_is_fast(data, group, metric) -> None:
    """A scoring metric and a spend metric answer in under 0.5 s for every grouping."""
    question = StructuredQuestion(metric=metric, group_by=group, version_mode="all")
    started = time.perf_counter()
    compute_query(question, *data)
    elapsed = time.perf_counter() - started
    assert elapsed < LIMIT_SECONDS, f"{metric} by {group.value}: {elapsed:.3f}s"
