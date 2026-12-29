"""Tests for campaign labels and calls by campaign (T043).

Rules: spec FR-010, FR-010a, FR-010b, FR-017a. Owner decisions: known campaigns are grouped by
campaign_id and sorted by count (highest first, ties by name), then "No campaign" and
"Unknown campaign" last; all unmatched IDs form one "Unknown campaign" group; loaded campaigns
with no calls are left out.
"""

import pytest

from analytics.metrics import NO_CAMPAIGN, UNKNOWN_CAMPAIGN, campaign_label, compute_summary
from conftest import CAMPAIGNS, make_call

NAMES = {c["campaign_id"]: c["name"] for c in CAMPAIGNS}


def test_label_is_campaign_name() -> None:
    """A loaded campaign ID shows the campaign's name."""
    assert campaign_label("cmp_01", NAMES) == "Search - Brand"


@pytest.mark.parametrize("value", [None, ""])
def test_empty_campaign_is_no_campaign(value) -> None:
    """An empty campaign ID means "No campaign" (FR-010)."""
    assert campaign_label(value, NAMES) == NO_CAMPAIGN == "No campaign"


def test_unmatched_campaign_is_unknown() -> None:
    """An ID not in the loaded campaigns is "Unknown campaign", distinct from none (FR-010a)."""
    assert campaign_label("cmp_99", NAMES) == UNKNOWN_CAMPAIGN == "Unknown campaign"


def test_names_follow_currently_loaded_campaigns() -> None:
    """Names resolve at request time: loading campaigns later replaces Unknown (FR-010b)."""
    calls = [make_call("c_1", campaign_id="cmp_02")]
    before = compute_summary(calls, [])
    assert [g.label for g in before.calls_by_campaign] == ["Unknown campaign"]
    after = compute_summary(calls, CAMPAIGNS)
    assert [g.label for g in after.calls_by_campaign] == ["Social - Promo"]


def test_dropped_campaign_becomes_unknown_again() -> None:
    """After a campaigns Replace removes an ID, its calls show "Unknown campaign" (FR-010b)."""
    calls = [make_call("c_1", campaign_id="cmp_01")]
    remaining = [c for c in CAMPAIGNS if c["campaign_id"] != "cmp_01"]
    labels = [g.label for g in compute_summary(calls, remaining).calls_by_campaign]
    assert labels == ["Unknown campaign"]


def test_calls_by_campaign_counts_shares_and_order() -> None:
    """Counts and shares per campaign; groups last; unmatched IDs combined (FR-017a)."""
    calls = [
        make_call("c_1", campaign_id="cmp_02"),
        make_call("c_2", campaign_id="cmp_01"),
        make_call("c_3", campaign_id="cmp_01"),
        make_call("c_4", campaign_id=None),
        make_call("c_5", campaign_id="cmp_98"),
        make_call("c_6", campaign_id="cmp_99"),
        make_call("c_7", campaign_id="cmp_99"),
        make_call("c_8", campaign_id="cmp_02"),
        make_call("c_9", campaign_id="cmp_02"),
        make_call("c_10", campaign_id=None),
    ]
    groups = compute_summary(calls, CAMPAIGNS).calls_by_campaign
    assert [(g.label, g.count) for g in groups] == [
        ("Social - Promo", 3),
        ("Search - Brand", 2),
        ("No campaign", 2),
        ("Unknown campaign", 3),
    ]
    assert groups[0].share == pytest.approx(0.3)
    assert all(g.denominator == 10 for g in groups)
    assert sum(g.share for g in groups) == pytest.approx(1.0)


def test_ties_are_ordered_by_name() -> None:
    """Campaigns with equal counts are listed alphabetically."""
    calls = [make_call("c_1", campaign_id="cmp_02"), make_call("c_2", campaign_id="cmp_01")]
    labels = [g.label for g in compute_summary(calls, CAMPAIGNS).calls_by_campaign]
    assert labels == ["Search - Brand", "Social - Promo"]


def test_campaigns_with_same_name_stay_separate() -> None:
    """Two campaign IDs sharing a name are separate rows (grouped by ID)."""
    campaigns = [
        {"campaign_id": "a", "name": "Promo", "channel": "social", "daily_budget_usd": 1.0},
        {"campaign_id": "b", "name": "Promo", "channel": "social", "daily_budget_usd": 1.0},
    ]
    calls = [make_call("c_1", campaign_id="a"), make_call("c_2", campaign_id="b")]
    groups = compute_summary(calls, campaigns).calls_by_campaign
    assert [(g.label, g.count) for g in groups] == [("Promo", 1), ("Promo", 1)]


def test_loaded_campaigns_without_calls_are_left_out() -> None:
    """A loaded campaign with no calls does not appear."""
    calls = [make_call("c_1", campaign_id="cmp_01")]
    labels = [g.label for g in compute_summary(calls, CAMPAIGNS).calls_by_campaign]
    assert labels == ["Search - Brand"]
