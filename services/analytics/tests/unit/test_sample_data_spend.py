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


@pytest.fixture(scope="module", params=["latest", "all"])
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
    """The sample period runs Aug 31 to Oct 29, 2026 in location time: 60 days (SC-101)."""
    assert view.period is not None
    assert view.period.days == ref["period_days"] == 60
    assert view.period.start.isoformat() == ref["period_start"] == "2026-08-31"
    assert view.period.end.isoformat() == ref["period_end"] == "2026-10-29"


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


def test_non_lead_numbers_match(view, ref) -> None:
    """Non-lead share, spend on non-leads and tags match the reference (US2)."""
    all_share = ref["all_non_leads"] / ref["all_calls"]
    got = {row.label: row for row in view.campaigns}
    for label, want in ref["campaigns"].items():
        row = got[label]
        assert row.non_lead_share.value == pytest.approx(want["non_leads"] / want["calls"])
        if want["spend_on_non_leads"] is None:
            assert row.spend_on_non_leads.value is None
        else:
            assert row.spend_on_non_leads.value == pytest.approx(want["spend_on_non_leads"])
        assert row.above_average_non_leads is (want["non_leads"] / want["calls"] > all_share)
    totals = view.totals
    assert totals is not None
    assert totals.spend_on_non_leads.value == pytest.approx(ref["totals"]["spend_on_non_leads"],
                                                            abs=CENT)
    assert totals.all_calls_non_lead_share.value == pytest.approx(all_share)


def test_latest_sample_non_lead_figures(view, mode) -> None:
    """Latest mode: $29,938.22 spend on non-leads; 32.4% of 5,000 calls (quickstart #5, #6)."""
    if mode != "latest":
        pytest.skip("latest-mode figures")
    totals = view.totals
    assert totals is not None
    assert totals.spend_on_non_leads.value == pytest.approx(29938.22, abs=CENT)
    share = totals.all_calls_non_lead_share
    assert (share.numerator, share.denominator) == (1620, 5000)


@pytest.mark.parametrize("table", ["channels", "locations"])
def test_channel_and_location_rows_match(view, ref, table) -> None:
    """Channel and location rows match the reference (US3)."""
    got = {row.label: row for row in getattr(view, table)}
    assert set(got) == set(ref[table])
    for label, want in ref[table].items():
        row = got[label]
        assert (row.calls, row.leads, row.bookings, row.non_leads) == (
            want["calls"], want["leads"], want["bookings"], want["non_leads"]), label
        assert (row.spend or 0.0) == pytest.approx(want["spend"], abs=CENT), label


def test_table_invariants(view, ref) -> None:
    """Calls add up in every table; location spend adds up to total spend (SC-103)."""
    for table in (view.campaigns, view.channels, view.locations):
        assert sum(r.calls for r in table) == ref["all_calls"]
        assert sum(r.non_leads for r in table) == ref["all_non_leads"]
    assert sum(r.spend or 0 for r in view.locations) == pytest.approx(ref["total_spend"], abs=CENT)
    assert sum(r.spend or 0 for r in view.channels) == pytest.approx(ref["total_spend"], abs=CENT)


def test_paid_search_spend(view) -> None:
    """Paid search channel spend is $58,800.00 (quickstart #8)."""
    paid = next(r for r in view.channels if r.label == "Paid search")
    assert paid.spend == pytest.approx(58800.0)


def test_all_versions_sample_figures(view, mode) -> None:
    """All mode: 5,411 calls, same $85,800.00 spend, $28,303.57 on non-leads (quickstart #10)."""
    if mode != "all":
        pytest.skip("all-versions figures")
    assert sum(r.calls for r in view.campaigns) == 5411
    assert view.totals is not None
    assert view.totals.spend == pytest.approx(85800.0)
    assert view.totals.spend_on_non_leads.value == pytest.approx(28303.57, abs=CENT)
