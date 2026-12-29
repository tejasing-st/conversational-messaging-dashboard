"""Unit tests for required key steps and rule bands (spec 3 task T013; FR-202, FR-215)."""

import pytest

from analytics.scoring import (
    BAND_GOOD,
    BAND_OK,
    BAND_POOR,
    NO_CONVERSATION,
    NOT_ANSWERED,
    required_key_steps,
    rule_band,
)

ALL_KEY = ["greeting", "identify_need", "qualify", "offer_booking", "wrap_up"]


def _call(outcome: str | None, answered: bool = True) -> dict:
    """Build the call fields rule_band reads."""
    return {"call_id": "c_1", "answered": answered, "outcome": outcome}


def _conv(steps: list[str], objection: bool = False) -> dict:
    """Build a conversation as Ingestion returns it."""
    return {"call_id": "c_1", "steps": steps, "objection_raised": objection, "transcript": ""}


def test_required_steps_without_objection() -> None:
    """Without an objection the required key steps are identify_need, qualify, offer_booking."""
    assert required_key_steps(False) == {"identify_need", "qualify", "offer_booking"}


def test_required_steps_with_objection() -> None:
    """An objection adds handle_objection to the required key steps."""
    assert required_key_steps(True) == {
        "identify_need", "qualify", "offer_booking", "handle_objection",
    }


@pytest.mark.parametrize("outcome", ["booked", "qualified_lead"])
def test_good_needs_lead_outcome_and_all_steps(outcome: str) -> None:
    """Good: booked or qualified lead, with every required key step."""
    assert rule_band(_call(outcome), _conv(ALL_KEY)) == BAND_GOOD


def test_objection_without_handling_is_not_good() -> None:
    """A raised objection that was not handled stops Good; 3 of 4 steps still makes OK."""
    assert rule_band(_call("booked"), _conv(ALL_KEY, objection=True)) == BAND_OK


def test_objection_handled_is_good() -> None:
    """A raised and handled objection with the other key steps is Good."""
    steps = ALL_KEY[:3] + ["handle_objection"] + ALL_KEY[3:]
    assert rule_band(_call("booked"), _conv(steps, objection=True)) == BAND_GOOD


def test_ok_with_two_key_steps() -> None:
    """OK: at least two required key steps, whatever the outcome."""
    assert rule_band(_call("not_qualified"), _conv(["identify_need", "qualify"])) == BAND_OK


def test_ok_for_qualified_lead_with_few_steps() -> None:
    """OK: a qualified lead with fewer than two key steps."""
    assert rule_band(_call("qualified_lead"), _conv(["greeting"])) == BAND_OK


def test_booked_with_one_key_step_is_poor() -> None:
    """Booked with only one key step is neither Good nor OK."""
    assert rule_band(_call("booked"), _conv(["greeting", "offer_booking"])) == BAND_POOR


def test_poor_otherwise() -> None:
    """Poor: under two key steps and not a qualified lead."""
    assert rule_band(_call("not_qualified"), _conv(["greeting", "qualify"])) == BAND_POOR
    assert rule_band(_call(None), _conv(["greeting"])) == BAND_POOR


def test_answered_without_conversation() -> None:
    """An answered call with no conversation is in the No conversation data group."""
    assert rule_band(_call("booked"), None) == NO_CONVERSATION


def test_not_answered() -> None:
    """A call that was not answered is Not answered, even with a conversation."""
    assert rule_band(_call("missed", answered=False), None) == NOT_ANSWERED
    assert rule_band(_call("missed", answered=False), _conv(ALL_KEY)) == NOT_ANSWERED
