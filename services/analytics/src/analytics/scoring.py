"""Conversation steps, required key steps and rule bands (spec 3 FR-202, FR-215).

Pure functions over call versions and conversations as Ingestion returns them (JSON
dictionaries), so they can be tested without HTTP. See data-model.md "Derived values".
"""

from typing import Any

BAND_GOOD = "Good"
BAND_OK = "OK"
BAND_POOR = "Poor"
NO_CONVERSATION = "No conversation data"
NOT_ANSWERED = "Not answered"

# Steps in display order with their plain names (FR-201).
STEPS: list[tuple[str, str]] = [
    ("greeting", "Greeting"),
    ("identify_need", "Identify need"),
    ("qualify", "Qualify"),
    ("quote_price", "Quote price"),
    ("handle_objection", "Handle objection"),
    ("confirm_details", "Confirm details"),
    ("offer_booking", "Offer booking"),
    ("wrap_up", "Wrap up"),
]
STEP_NAMES: dict[str, str] = dict(STEPS)

BASE_KEY_STEPS = frozenset({"identify_need", "qualify", "offer_booking"})
OBJECTION_STEP = "handle_objection"
LEAD_OUTCOMES = frozenset({"booked", "qualified_lead"})
OK_MIN_KEY_STEPS = 2

Call = dict[str, Any]
Conversation = dict[str, Any]


def required_key_steps(objection_raised: bool) -> set[str]:
    """Return the key steps a call must include (FR-202).

    Args:
        objection_raised: Whether the caller raised an objection.

    Returns:
        identify_need, qualify and offer_booking, plus handle_objection when an objection was
        raised.
    """
    steps = set(BASE_KEY_STEPS)
    if objection_raised:
        steps.add(OBJECTION_STEP)
    return steps


def rule_band(call: Call, conversation: Conversation | None) -> str:
    """Score one call by the fixed rules (FR-215).

    Good: outcome booked or qualified_lead and every required key step present. OK: at least
    two required key steps present, or a qualified lead. Poor: everything else.

    Args:
        call: A call version (reads answered and outcome).
        conversation: Its conversation, or None when none is loaded.

    Returns:
        "Good", "OK" or "Poor"; "No conversation data" for an answered call without a
        conversation; "Not answered" for a call that was not answered.
    """
    if not call["answered"]:
        return NOT_ANSWERED
    if conversation is None:
        return NO_CONVERSATION
    required = required_key_steps(bool(conversation["objection_raised"]))
    present = len(required & set(conversation["steps"]))
    outcome = call.get("outcome")
    if outcome in LEAD_OUTCOMES and present == len(required):
        return BAND_GOOD
    if present >= OK_MIN_KEY_STEPS or outcome == "qualified_lead":
        return BAND_OK
    return BAND_POOR
