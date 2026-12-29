"""Speed check for the spend calculation over the sample data (T041; SC-107).

The page target is 2 seconds end to end; the calculation alone must take well under half a
second so fetching from Ingestion, the gateway hop and drawing fit in the rest.
"""

import time

from analytics.models import VersionMode
from analytics.spend import compute_spend_view
from sample_reference import as_ingestion_campaigns, as_ingestion_rows, read_sample

LIMIT_SECONDS = 0.5


def test_spend_view_over_sample_data_is_fast() -> None:
    """compute_spend_view over 5,411 call rows runs in under 0.5 s in both modes."""
    calls = as_ingestion_rows(read_sample("calls.csv"))
    campaigns = as_ingestion_campaigns(read_sample("campaigns.csv"))
    locations = read_sample("locations.csv")
    for mode in (VersionMode.latest, VersionMode.all):
        started = time.perf_counter()
        compute_spend_view(calls, campaigns, locations, mode)
        elapsed = time.perf_counter() - started
        assert elapsed < LIMIT_SECONDS, f"{mode.value}: {elapsed:.3f}s"
