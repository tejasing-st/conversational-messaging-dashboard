"""Confidence badges for shown rates (spec 3 FR-225 to FR-227; research R6).

A rate's confidence comes from the calls behind it (its denominator's calls, or the row's calls
for spend-based figures) and how many of those calls have an empty outcome. Missed and
voicemail are outcomes, so they do not count as missing.
"""

from analytics.models import Confidence, ConfidenceLevel, Figure

HIGH_MIN_CALLS = 100
LOW_BELOW_CALLS = 30
HIGH_BELOW_MISSING = 0.10
LOW_ABOVE_MISSING = 0.25


def _calls_text(calls: int) -> str:
    """Return 'based on N calls' with the right plural."""
    return f"based on {calls} call" + ("" if calls == 1 else "s")


def _missing_text(share: float) -> str:
    """Return the plain gap reason for a missing-outcome share."""
    return f"{round(share * 100)}% of calls have no outcome yet"


def confidence(calls: int, missing_outcome: int) -> Confidence | None:
    """Work out the confidence level and its plain reason.

    Low when under 30 calls or over 25% missing; High when at least 100 calls and under 10%
    missing; Medium otherwise. The reason names size first, then gaps.

    Args:
        calls: Calls behind the rate.
        missing_outcome: How many of those calls have an empty outcome.

    Returns:
        The confidence, or None when no calls are behind the rate (the UI shows "—").
    """
    if calls <= 0:
        return None
    share = missing_outcome / calls
    if calls < LOW_BELOW_CALLS:
        level, why = ConfidenceLevel.low, _calls_text(calls)
    elif share > LOW_ABOVE_MISSING:
        level, why = ConfidenceLevel.low, _missing_text(share)
    elif calls >= HIGH_MIN_CALLS and share < HIGH_BELOW_MISSING:
        level, why = ConfidenceLevel.high, _calls_text(calls)
    elif calls < HIGH_MIN_CALLS:
        level, why = ConfidenceLevel.medium, _calls_text(calls)
    else:
        level, why = ConfidenceLevel.medium, _missing_text(share)
    return Confidence(level=level, reason=f"{level.value}: {why}", calls=calls,
                      missing_outcome=missing_outcome)


def figure_with_confidence(
    numerator: float,
    denominator: float,
    label: str,
    note: str,
    calls: int,
    missing_outcome: int,
) -> Figure:
    """Build a spec 2 Figure and attach confidence when it has a value.

    Args:
        numerator: Top of the calculation.
        denominator: What it is divided by.
        label: Plain name of the denominator, e.g. "answered calls".
        note: Message shown when the denominator is zero.
        calls: Calls behind the rate (for confidence).
        missing_outcome: How many of those calls have an empty outcome.

    Returns:
        The figure; value and confidence are None when the denominator is zero.
    """
    if denominator == 0:
        return Figure(value=None, numerator=numerator, denominator=denominator,
                      denominator_label=label, note=note)
    return Figure(value=numerator / denominator, numerator=numerator, denominator=denominator,
                  denominator_label=label, confidence=confidence(calls, missing_outcome))
