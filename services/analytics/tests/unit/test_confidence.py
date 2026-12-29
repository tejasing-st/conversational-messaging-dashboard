"""Unit tests for the confidence rule (spec 3 task T011; research R6; FR-225 to FR-227)."""

import pytest

from analytics.confidence import confidence, figure_with_confidence


@pytest.mark.parametrize(
    ("calls", "missing", "level", "reason"),
    [
        (183, 0, "High", "High: based on 183 calls"),
        (100, 9, "High", "High: based on 100 calls"),          # exactly 100, 9% missing
        (100, 10, "Medium", "Medium: 10% of calls have no outcome yet"),  # exactly 10%
        (99, 0, "Medium", "Medium: based on 99 calls"),
        (30, 0, "Medium", "Medium: based on 30 calls"),         # exactly 30
        (29, 0, "Low", "Low: based on 29 calls"),
        (22, 20, "Low", "Low: based on 22 calls"),               # size named before gaps
        (200, 28, "Medium", "Medium: 14% of calls have no outcome yet"),
        (200, 50, "Medium", "Medium: 25% of calls have no outcome yet"),  # exactly 25%
        (200, 52, "Low", "Low: 26% of calls have no outcome yet"),
        (50, 5, "Medium", "Medium: based on 50 calls"),          # size first at Medium too
        (40, 20, "Low", "Low: 50% of calls have no outcome yet"),
    ],
)
def test_levels_and_reasons(calls: int, missing: int, level: str, reason: str) -> None:
    """Thresholds 100/30 calls and 10%/25% empty outcome, with boundary cases."""
    result = confidence(calls, missing)
    assert result is not None
    assert result.level == level
    assert result.reason == reason
    assert result.calls == calls
    assert result.missing_outcome == missing


def test_one_call_wording() -> None:
    """One call reads 'based on 1 call'."""
    assert confidence(1, 0).reason == "Low: based on 1 call"


def test_zero_calls_has_no_confidence() -> None:
    """A rate with zero calls behind it shows no badge (FR-227)."""
    assert confidence(0, 0) is None


def test_figure_with_confidence_sets_both() -> None:
    """The helper builds the spec 2 Figure and attaches confidence from the calls behind it."""
    fig = figure_with_confidence(30, 120, "answered calls", "No answered calls.", 120, 6)
    assert fig.value == 0.25
    assert fig.denominator == 120
    assert fig.denominator_label == "answered calls"
    assert fig.confidence.level == "High"


def test_figure_with_confidence_empty_has_no_badge() -> None:
    """A null figure carries its note and no confidence."""
    fig = figure_with_confidence(0, 0, "answered calls", "No answered calls.", 0, 0)
    assert fig.value is None
    assert fig.note == "No answered calls."
    assert fig.confidence is None
