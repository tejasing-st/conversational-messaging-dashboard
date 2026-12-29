"""Checking takeaways' figures and numbers against the page (spec 4 task T043; FR-316)."""

import pytest

from ai.takeaways import (
    UNCHECKED_MESSAGE,
    Citation,
    FigureItem,
    ModelTakeaway,
    check_takeaways,
    display_forms,
)

FIGS = [
    FigureItem("rate", "Booking rate", "percent", 0.41236),
    FigureItem("rev", "Revenue", "money", 1234.56),
    FigureItem("calls", "Calls", "count", 1234),
    FigureItem("dur", "Average call length", "seconds", 314.4),
    FigureItem("ros", "Return on spend", "ratio", 3.4129),
]


@pytest.mark.parametrize(("fig", "accepted", "rejected"), [
    (FIGS[0], ["41.2%", "41%"], ["41.24%", "0.41", "42%"]),
    (FIGS[1], ["$1,234.56", "$1234.56", "$1,235", "$1235"], ["$1,234.5", "$1,234"]),
    (FIGS[2], ["1234", "1,234"], ["1,230", "1.2k"]),
    (FIGS[3], ["5:14", "314", "5m 14s"], ["5:15", "315"]),
    (FIGS[4], ["3.41", "3.4", "$3.41 per $1"], ["3.413", "3"]),
])
def test_display_forms(fig, accepted, rejected) -> None:
    """Each kind accepts the page's roundings and nothing else."""
    forms = display_forms(fig)
    for shown in accepted:
        assert "".join(shown.lower().split()) in forms, shown
    for shown in rejected:
        assert "".join(shown.lower().split()) not in forms, shown


def _take(statement, cited, step="Do the next thing."):
    """A model takeaway."""
    return ModelTakeaway(statement=statement, next_step=step,
                         cited=[Citation(figure_id=f, shown_value=v) for f, v in cited])


GOOD = [
    _take("Booking rate is 41.2% across all calls.", [("rate", "41.2%")]),
    _take("Revenue reached $1,235 overall.", [("rev", "$1,235")]),
    _take("You had 1,234 calls averaging 5m 14s.", [("calls", "1,234"), ("dur", "5m 14s")]),
    _take("Return on spend is $3.41 per $1.", [("ros", "$3.41 per $1")]),
]


def test_all_good_takeaways_are_kept() -> None:
    """Takeaways whose figures and numbers match are kept, with labels and shown values."""
    result = check_takeaways(GOOD, FIGS)
    assert (result.status, result.dropped, len(result.takeaways)) == ("ok", 0, 4)
    first = result.takeaways[0]
    assert [f.model_dump() for f in first.figures] == [
        {"label": "Booking rate", "shown_value": "41.2%"}]
    assert result.message is None


def test_unknown_figure_or_wrong_value_drops_takeaway() -> None:
    """An unknown figure_id or a shown value at the wrong rounding drops that takeaway."""
    bad = [_take("Spend is $9.", [("nope", "$9")]),
           _take("Booking rate is 41.24%.", [("rate", "41.24%")])]
    result = check_takeaways(GOOD[:3] + bad, FIGS)
    assert (result.status, result.dropped, len(result.takeaways)) == ("ok", 2, 3)


def test_number_in_statement_not_cited_drops_takeaway() -> None:
    """A number in the statement that isn't a cited figure's form drops it (analysis I3)."""
    sneaky = _take("Booking rate is 41.2%, up 7% on last week.", [("rate", "41.2%")])
    result = check_takeaways(GOOD[:3] + [sneaky], FIGS)
    assert result.dropped == 1 and len(result.takeaways) == 3


def test_takeaway_without_figures_is_dropped() -> None:
    """Every takeaway must cite at least one figure."""
    result = check_takeaways(GOOD[:3] + [_take("Answer more calls.", [])], FIGS)
    assert result.dropped == 1


def test_fewer_than_three_kept_is_unchecked() -> None:
    """Under 3 kept: unchecked, no takeaways, the message, and the dropped count."""
    result = check_takeaways(GOOD[:2] + [_take("Spend is $9.", [("nope", "$9")])], FIGS)
    assert (result.status, result.takeaways, result.dropped) == ("unchecked", [], 1)
    assert result.message == UNCHECKED_MESSAGE
    assert UNCHECKED_MESSAGE == ("The AI answer could not be checked against the page, so no "
                                 "takeaways are shown.")


def test_at_most_five_are_kept() -> None:
    """More than 5 passing takeaways are cut to 5."""
    result = check_takeaways(GOOD + GOOD, FIGS)
    assert len(result.takeaways) == 5
