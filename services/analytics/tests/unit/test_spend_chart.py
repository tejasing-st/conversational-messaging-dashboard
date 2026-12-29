"""Campaign chart bars (T023; data-model.md "Tables" Chart bars; FR-117a)."""

import pytest

from analytics.spend import compute_spend_view
from conftest import SPEND_CAMPAIGNS, SPEND_LOCATIONS, spend_calls


def test_one_bar_per_campaign_with_spend_in_table_order() -> None:
    """Bars follow the campaign table, skipping rows with $0 or unknown spend."""
    view = compute_spend_view(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    assert [b.label for b in view.chart] == ["Paid Search", "Social Ads", "Idle Display"]


def test_bars_split_spend_into_non_lead_and_other() -> None:
    """Each bar: spend on non-leads plus other spend = spend; no-call campaigns all other."""
    view = compute_spend_view(spend_calls(), SPEND_CAMPAIGNS, SPEND_LOCATIONS)
    bars = {b.label: (b.non_lead_spend, b.other_spend) for b in view.chart}
    assert bars["Paid Search"] == (pytest.approx(75.0), pytest.approx(225.0))
    assert bars["Social Ads"] == (pytest.approx(150.0), pytest.approx(0.0))
    assert bars["Idle Display"] == (0.0, 60.0)
