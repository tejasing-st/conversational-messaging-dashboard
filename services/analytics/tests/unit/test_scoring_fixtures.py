"""Checks that the spec 3 fixtures match their hand-computed counts (task T018)."""

from collections import Counter

from conftest import SCORING_EXPECTED, scoring_calls, scoring_conversations

from analytics.metrics import latest_versions
from analytics.scoring import BAND_GOOD, BAND_OK, BAND_POOR, NO_CONVERSATION, NOT_ANSWERED, rule_band


def test_fixture_bands_match_expected() -> None:
    """Rule bands over the latest fixture calls give the hand-computed totals."""
    convs = {c["call_id"]: c for c in scoring_conversations()}
    bands = Counter(rule_band(c, convs.get(c["call_id"])) for c in latest_versions(scoring_calls()))
    exp = SCORING_EXPECTED["all"]
    assert bands[BAND_GOOD] == exp["good"]
    assert bands[BAND_OK] == exp["ok"]
    assert bands[BAND_POOR] == exp["poor"]
    assert bands[NO_CONVERSATION] == exp["no_conversation"]
    assert bands[NOT_ANSWERED] == exp["not_answered"]
