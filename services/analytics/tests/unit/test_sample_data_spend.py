"""Independent-calculation check of the Spend page over the sample data (T016, SC-101, SC-102).

Reference numbers come from tests/spend_reference.py, which reads sample-data/*.csv directly
and imports nothing from the analytics package. Only the comparison calls compute_spend_view,
fed with the same rows Ingestion would return.
"""

import pytest

from analytics.spend import compute_spend_view
from sample_reference import as_ingestion_campaigns, as_ingestion_rows, read_sample
from spend_reference import reference

CENT = 0.01


@pytest.fixture(scope="module", params=["latest"])
def mode(request) -> str:
    """Version modes checked against the reference."""
    return request.param


@pytest.fixture(scope="module")
def view(mode):
    """The spend view for the sample data in the given mode."""
    return compute_spend_view(
        as_ingestion_rows(read_sample("calls.csv")),
        as_ingestion_campaigns(read_sample("campaigns.csv")),
        read_sample("locations.csv"),
        mode,
    )


@pytest.fixture(scope="module")
def ref(mode) -> dict:
    """Reference numbers for the given mode."""
    return reference(mode)


def test_period_is_60_days(view, ref) -> None:
    """The sample period runs Sep 1 to Oct 30, 2026: 60 days (SC-101)."""
    assert view.period is not None
    assert view.period.days == ref["period_days"] == 60
    assert view.period.start.isoformat() == ref["period_start"] == "2026-09-01"
    assert view.period.end.isoformat() == ref["period_end"] == "2026-10-30"


def test_total_spend_is_85800(view, ref) -> None:
    """Total spend for the sample data is $85,800.00 (SC-101)."""
    assert view.totals is not None
    assert view.totals.spend == pytest.approx(ref["total_spend"], abs=CENT)
    assert ref["total_spend"] == pytest.approx(85800.0)


def test_campaign_rows_match(view, ref) -> None:
    """Every campaign row's spend and counts match the reference."""
    got = {row.label: row for row in view.campaigns}
    assert set(got) == set(ref["campaigns"])
    for label, want in ref["campaigns"].items():
        row = got[label]
        if want["spend"] is None:
            assert row.spend is None
        else:
            assert row.spend == pytest.approx(want["spend"], abs=CENT)
        assert (row.calls, row.leads, row.bookings, row.non_leads) == (
            want["calls"], want["leads"], want["bookings"], want["non_leads"]), label
        assert row.booked_revenue == pytest.approx(want["booked_revenue"], abs=CENT)


def test_totals_match(view, ref) -> None:
    """Totals counts and cost numbers match the reference (paid campaigns only)."""
    totals, want = view.totals, ref["totals"]
    assert totals is not None
    assert (totals.calls, totals.leads, totals.bookings) == (
        want["calls"], want["leads"], want["bookings"])
    assert totals.booked_revenue == pytest.approx(want["booked_revenue"], abs=CENT)
    assert totals.cost_per_lead.value == pytest.approx(want["spend"] / want["leads"])
    assert totals.return_on_spend.value == pytest.approx(want["booked_revenue"] / want["spend"])
