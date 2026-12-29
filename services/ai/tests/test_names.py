"""Closest-name matching for question filters (spec 4 task T019; research R8)."""

from ai.names import resolve_name, suggest_names

CHANNELS = [{"key": "social", "label": "Social"}, {"key": "paid_search", "label": "Paid Search"},
            {"key": "organic", "label": "Organic"}]
CAMPAIGNS = [{"key": "cmp_paid", "label": "Paid Search Spring"},
             {"key": "cmp_social", "label": "Social Ads"}]
AGENTS = [{"key": "agt_25", "label": "Maria Lopez"}, {"key": "agt_26", "label": "Sam Lee"}]


def test_matching_ignores_case_and_spaces() -> None:
    """"paid search", "PaidSearch" and "PAID  SEARCH" all match the Paid Search channel."""
    for name in ("paid search", "PaidSearch", "PAID  SEARCH", " Paid Search "):
        assert resolve_name(name, CHANNELS) == "paid_search"


def test_channels_match_on_label_or_key() -> None:
    """A channel matches on its display name or its key."""
    assert resolve_name("Social", CHANNELS) == "social"
    assert resolve_name("paid_search", CHANNELS) == "paid_search"


def test_campaigns_match_on_name_or_id() -> None:
    """A campaign matches on its name or its ID."""
    assert resolve_name("social ads", CAMPAIGNS) == "cmp_social"
    assert resolve_name("cmp_paid", CAMPAIGNS) == "cmp_paid"


def test_agents_match_on_name_or_id() -> None:
    """An agent matches on its name or its ID."""
    assert resolve_name("maria lopez", AGENTS) == "agt_25"
    assert resolve_name("AGT_26", AGENTS) == "agt_26"


def test_unknown_name_resolves_to_none() -> None:
    """A name that isn't known gives None."""
    assert resolve_name("Billboards", CHANNELS) is None


def test_suggestions_are_close_labels_up_to_three() -> None:
    """Close names are suggested by label, at most 3, closest first."""
    assert suggest_names("Socail", CHANNELS) == ["Social"]
    assert suggest_names("Social Add", CAMPAIGNS) == ["Social Ads"]
    many = [{"key": f"k{i}", "label": f"Location {i}"} for i in range(6)]
    assert len(suggest_names("Location", many)) == 3


def test_no_suggestions_when_nothing_is_close() -> None:
    """Nothing at or above cutoff 0.6 gives an empty list."""
    assert suggest_names("Billboards", CHANNELS) == []
