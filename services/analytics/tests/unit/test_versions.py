"""Tests for latest-version selection (T041).

The latest version of a call is the CallVersion with the greatest updated_at for its call_id
(data-model.md "Call (derived, not stored)").
"""

from analytics.metrics import latest_versions
from conftest import make_call


def test_single_versions_are_kept() -> None:
    """Calls with one version each are all returned."""
    calls = [make_call("c_1"), make_call("c_2")]
    assert sorted(c["call_id"] for c in latest_versions(calls)) == ["c_1", "c_2"]


def test_greatest_updated_at_wins() -> None:
    """Of several versions of one call, only the latest update remains."""
    calls = [
        make_call("c_3", updated_at="2026-10-14T21:47:04Z", outcome=None),
        make_call("c_3", updated_at="2026-10-16T21:12:26Z", outcome="qualified_lead"),
        make_call("c_3", updated_at="2026-10-15T08:00:00Z", outcome="missed"),
    ]
    result = latest_versions(calls)
    assert len(result) == 1
    assert result[0]["outcome"] == "qualified_lead"


def test_order_of_input_does_not_matter() -> None:
    """The latest version is picked by time, not by position in the list."""
    newer = make_call("c_1", updated_at="2026-10-13T00:00:00Z", outcome="booked")
    older = make_call("c_1", updated_at="2026-10-12T00:00:00Z", outcome="missed")
    assert latest_versions([newer, older])[0]["outcome"] == "booked"
    assert latest_versions([older, newer])[0]["outcome"] == "booked"


def test_times_compare_as_times_not_text() -> None:
    """Offsets are compared as real times (12:00+02:00 is earlier than 11:00Z)."""
    earlier = make_call("c_1", updated_at="2026-10-12T12:00:00+02:00", outcome="missed")
    later = make_call("c_1", updated_at="2026-10-12T11:00:00Z", outcome="booked")
    assert latest_versions([later, earlier])[0]["outcome"] == "booked"


def test_empty_input() -> None:
    """No calls gives no latest versions."""
    assert latest_versions([]) == []
