"""Tests for building a call's history (T062, spec FR-019, FR-020, FR-020a, FR-020b).

Owner decisions: Analytics sends display-ready fields (plain labels as keys, display text as
values) in a fixed order; empty outcome shows "Unknown / not yet classified", empty campaign
"No campaign", other empty values "—".
"""

from analytics.history import FIELD_ORDER, build_history
from conftest import CAMPAIGNS, make_call

LOCATIONS = [{"location_id": "loc_01", "name": "Northside Office", "timezone": "America/New_York"}]


def test_versions_are_ordered_by_update_time() -> None:
    """Versions are listed oldest update first, whatever the input order."""
    calls = [
        make_call("c_1", updated_at="2026-10-16T21:12:26Z"),
        make_call("c_1", updated_at="2026-10-14T21:47:04Z"),
        make_call("c_1", updated_at="2026-10-15T08:00:00Z"),
    ]
    history = build_history("c_1", calls, CAMPAIGNS, LOCATIONS)
    assert history.call_id == "c_1"
    assert [v.updated_at for v in history.versions] == [
        "2026-10-14T21:47:04Z", "2026-10-15T08:00:00Z", "2026-10-16T21:12:26Z",
    ]


def test_only_the_requested_call_is_included() -> None:
    """Versions of other calls are left out."""
    calls = [make_call("c_1"), make_call("c_2")]
    assert len(build_history("c_1", calls, CAMPAIGNS, LOCATIONS).versions) == 1


def test_unknown_call_returns_none() -> None:
    """A call ID with no versions gives None (the API turns this into 404)."""
    assert build_history("c_404", [make_call("c_1")], CAMPAIGNS, LOCATIONS) is None


def test_fields_are_display_ready_in_fixed_order() -> None:
    """Keys are plain labels in a fixed order; values are display text (FR-020, FR-020b)."""
    call = make_call(
        "c_1", started_at="2026-10-12T22:01:06Z", ended_at="2026-10-12T22:06:20Z",
        duration_seconds=314, caller_number_hash="h_a", tracking_number="+1-555-0111",
        campaign_id="cmp_01", marketing_channel="paid_search", location_id="loc_01",
        answered=True, outcome="qualified_lead", revenue_usd=1234.5, agent_id="agt_1",
    )
    fields = build_history("c_1", [call], CAMPAIGNS, LOCATIONS).versions[0].fields
    assert list(fields) == FIELD_ORDER
    assert fields == {
        "Start time": "Oct 12, 2026 22:01:06 UTC",
        "End time": "Oct 12, 2026 22:06:20 UTC",
        "Duration": "5m 14s",
        "Caller (anonymised)": "h_a",
        "Tracking number": "+1-555-0111",
        "Campaign": "Search - Brand",
        "Marketing channel": "Paid search",
        "Location": "Northside Office",
        "Answered": "Yes",
        "Outcome": "Qualified lead",
        "Revenue": "$1,234.50",
        "Agent": "agt_1",
    }


def test_empty_values_use_meaningful_words() -> None:
    """Empty outcome, campaign, revenue and agent show plain words or a dash."""
    call = make_call("c_1", outcome=None, campaign_id=None, revenue_usd=None, agent_id=None,
                     answered=False)
    fields = build_history("c_1", [call], CAMPAIGNS, LOCATIONS).versions[0].fields
    assert fields["Outcome"] == "Unknown / not yet classified"
    assert fields["Campaign"] == "No campaign"
    assert fields["Revenue"] == "—"
    assert fields["Agent"] == "—"
    assert fields["Answered"] == "No"


def test_unknown_campaign_and_location() -> None:
    """IDs not in the loaded data show "Unknown campaign" / "Unknown location" (FR-010a)."""
    call = make_call("c_1", campaign_id="cmp_99", location_id="loc_99")
    fields = build_history("c_1", [call], CAMPAIGNS, LOCATIONS).versions[0].fields
    assert fields["Campaign"] == "Unknown campaign"
    assert fields["Location"] == "Unknown location"


def test_no_raw_codes_in_display() -> None:
    """No underscores from codes such as not_qualified or paid_search appear (FR-020)."""
    call = make_call("c_1", outcome="not_qualified", marketing_channel="paid_search")
    version = build_history("c_1", [call], CAMPAIGNS, LOCATIONS).versions[0]
    assert "_" not in " ".join(version.fields)
    assert version.fields["Outcome"] == "Not qualified"


def test_first_version_has_no_changes() -> None:
    """The first version's changed_fields is empty."""
    history = build_history("c_1", [make_call("c_1")], CAMPAIGNS, LOCATIONS)
    assert history.versions[0].changed_fields == []


def test_changed_fields_compare_with_previous_version() -> None:
    """Fields whose stored value differs from the previous version are listed by label."""
    calls = [
        make_call("c_3", updated_at="2026-10-14T21:47:04Z", outcome=None, revenue_usd=None),
        make_call("c_3", updated_at="2026-10-16T21:12:26Z", outcome="qualified_lead",
                  revenue_usd=None),
        make_call("c_3", updated_at="2026-10-17T09:00:00Z", outcome="booked", revenue_usd=250.0,
                  agent_id="agt_9"),
    ]
    versions = build_history("c_3", calls, CAMPAIGNS, LOCATIONS).versions
    assert versions[1].changed_fields == ["Outcome"]
    assert versions[2].changed_fields == ["Outcome", "Revenue", "Agent"]


def test_update_time_alone_is_not_a_change() -> None:
    """A new version with identical stored values lists no changed fields."""
    calls = [
        make_call("c_1", updated_at="2026-10-12T00:00:00Z"),
        make_call("c_1", updated_at="2026-10-13T00:00:00Z"),
    ]
    assert build_history("c_1", calls, CAMPAIGNS, LOCATIONS).versions[1].changed_fields == []


def test_campaign_change_is_detected_by_stored_id() -> None:
    """Moving a call to another campaign counts as a Campaign change."""
    calls = [
        make_call("c_1", updated_at="2026-10-12T00:00:00Z", campaign_id="cmp_01"),
        make_call("c_1", updated_at="2026-10-13T00:00:00Z", campaign_id="cmp_02"),
    ]
    assert build_history("c_1", calls, CAMPAIGNS, LOCATIONS).versions[1].changed_fields == [
        "Campaign"
    ]


def test_agent_shows_name_from_agents_file() -> None:
    """The Agent field shows the agent's name when the agents file has one (FR-020)."""
    agents = [{"agent_id": "agt_1", "name": "Dana Ruiz", "type": "human"}]
    history = build_history("c_1", [make_call("c_1")], CAMPAIGNS, LOCATIONS, agents=agents)
    assert history.versions[0].fields["Agent"] == "Dana Ruiz"


def test_agent_falls_back_to_id_without_a_name() -> None:
    """With no agents file, or no name for the agent, the Agent field shows the agent ID."""
    nameless = [{"agent_id": "agt_1", "name": None, "type": "ai"}]
    assert build_history("c_1", [make_call("c_1")], CAMPAIGNS, LOCATIONS
                         ).versions[0].fields["Agent"] == "agt_1"
    assert build_history("c_1", [make_call("c_1")], CAMPAIGNS, LOCATIONS, agents=nameless
                         ).versions[0].fields["Agent"] == "agt_1"


def test_agent_change_is_still_detected_by_id() -> None:
    """A different agent ID is a change even when both agents share a name."""
    agents = [{"agent_id": "agt_1", "name": "Sam", "type": "human"},
              {"agent_id": "agt_2", "name": "Sam", "type": "human"}]
    calls = [make_call("c_1"), make_call("c_1", agent_id="agt_2", updated_at="2026-10-13T00:00:00Z")]
    history = build_history("c_1", calls, CAMPAIGNS, LOCATIONS, agents=agents)
    assert history.versions[1].changed_fields == ["Agent"]
