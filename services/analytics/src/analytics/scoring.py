"""Conversation steps, rule bands, the Scoring view and the AI judge sample (spec 3).

Covers FR-202 and FR-215 to FR-219.

Pure functions over call versions and conversations as Ingestion returns them (JSON
dictionaries), so they can be tested without HTTP. See data-model.md "Derived values".
"""

import hashlib
from collections import defaultdict
from typing import Any

from analytics.confidence import figure_with_confidence
from analytics.metrics import latest_versions
from analytics.models import (
    BandSummary,
    Disagreement,
    JudgeFailure,
    JudgeSampleItem,
    JudgeSection,
    ScoringView,
    VersionMode,
)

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
    ("wrap_up", "Wrap-up"),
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


# --- Scoring view and judge sample (FR-216 to FR-219) ----------------------------------------

BANDS = (BAND_GOOD, BAND_OK, BAND_POOR)
SAMPLE_SIZE = 100
MIN_AI_CALLS = 20
RULES_TEXT = (
    "Key steps are Identify need, Qualify and Offer booking, plus Handle objection when the "
    "caller raised an objection. Good: the call was booked or a qualified lead and every key "
    "step happened. OK: at least two key steps happened, or the call was a qualified lead. "
    "Poor: everything else. Answered calls with no conversation data are not banded."
)
CAPTION = "Shares are out of answered calls. Calls not answered are counted separately."
EMPTY_MESSAGE = "No calls loaded yet. Upload a calls file to see scoring."
AI_UNREACHABLE_MESSAGE = ("The AI judge can't be reached right now. The rule bands above still "
                          "work. Please try again in a minute.")
AI_OFF_MESSAGE = "AI scoring is off. Add a Claude key to turn it on."
JUDGE_NOTE = "The AI judge uses the latest version of each call."
DENOMINATOR = "answered calls"
NO_ANSWERED_NOTE = "No answered calls yet"
GROUPS = (("human", "Human agents"), ("ai", "AI agents"), (None, "Type unknown"))


def _band_summary(label: str, calls: list[Call], conversations: dict[str, Conversation],
                  not_answered: int | None) -> BandSummary:
    """Band counts and shares for a group's answered calls."""
    answered = [c for c in calls if c["answered"]]
    bands = [rule_band(c, conversations.get(c["call_id"])) for c in answered]
    missing = sum(c.get("outcome") is None for c in answered)

    def share(band: str):
        """One band's share of the answered calls, with confidence."""
        return figure_with_confidence(bands.count(band), len(answered), DENOMINATOR,
                                      NO_ANSWERED_NOTE, len(answered), missing)

    return BandSummary(label=label, answered=len(answered), good=share(BAND_GOOD),
                       ok=share(BAND_OK), poor=share(BAND_POOR),
                       no_conversation=share(NO_CONVERSATION), not_answered=not_answered)


def judge_section(summary: dict[str, Any] | None, latest_by_id: dict[str, Call]) -> JudgeSection:
    """Build the judge section from the AI service's judge summary (Analytics does the math).

    Args:
        summary: JudgeSummary JSON from the AI service, or None when it could not be reached.
        latest_by_id: Latest call version by call_id (for the agreement badge's missing count).

    Returns:
        The section: agreement = agreeing ÷ calls the judge scored; failures listed and left
        out of the denominator.
    """
    if summary is None:
        return JudgeSection(available=False, message=AI_UNREACHABLE_MESSAGE, note=JUDGE_NOTE)
    if not summary.get("ai_enabled"):
        return JudgeSection(available=False, message=summary.get("message") or AI_OFF_MESSAGE,
                            note=JUDGE_NOTE)
    verdicts = summary.get("verdicts") or []
    scored = [v for v in verdicts if v["status"] == "scored"]
    failed = [v for v in verdicts if v["status"] != "scored"]
    agreeing = sum(v["judge_band"] == v["rule_band"] for v in scored)
    missing = sum(latest_by_id.get(v["call_id"], {}).get("outcome") is None for v in scored)
    agreement = None
    if summary.get("has_run") and verdicts:
        agreement = figure_with_confidence(agreeing, len(scored), "calls the judge scored",
                                           "No calls scored yet", len(scored), missing)
    return JudgeSection(
        available=True, message=summary.get("message"), has_run=bool(summary.get("has_run")),
        sample_size=int(summary.get("sample_size") or 0), scored=len(scored), failed=len(failed),
        agreement=agreement,
        disagreements=[Disagreement(call_id=v["call_id"], rule_band=v["rule_band"],
                                    judge_band=v["judge_band"], reason=v.get("reason") or "")
                       for v in scored if v["judge_band"] != v["rule_band"]],
        failures=[JudgeFailure(call_id=v["call_id"], reason=v.get("reason") or "")
                  for v in failed],
        note=JUDGE_NOTE,
    )


def compute_scoring_view(
    calls: list[Call],
    conversations: list[Conversation],
    agents: list[dict[str, Any]],
    version_mode: VersionMode,
    judge_summary: dict[str, Any] | None,
) -> ScoringView:
    """Build the Scoring page (FR-215 to FR-219).

    Args:
        calls: Every stored call version.
        conversations: Every stored conversation.
        agents: Every stored agent.
        version_mode: Which call versions the band summaries count (the judge always uses the
            latest version).
        judge_summary: JudgeSummary JSON from the AI service, or None when unreachable.

    Returns:
        Band summaries for All agents, Human, AI (and Type unknown when any) and the judge
        section.
    """
    latest = latest_versions(calls)
    judge = judge_section(judge_summary, {c["call_id"]: c for c in latest})
    base = {"version_mode": version_mode, "conversations_loaded": bool(conversations),
            "rules_text": RULES_TEXT, "caption": CAPTION, "judge": judge}
    counted = latest if version_mode == VersionMode.latest else list(calls)
    if not counted:
        return ScoringView(has_data=False, empty_message=EMPTY_MESSAGE, summaries=[], **base)

    by_call = {c["call_id"]: c for c in conversations}
    types = {a["agent_id"]: a["type"] for a in agents}
    by_type: dict[str | None, list[Call]] = defaultdict(list)
    for call in counted:
        if call["answered"]:
            by_type[types.get(call.get("agent_id"))].append(call)
    not_answered = sum(not c["answered"] for c in counted)
    summaries = [_band_summary("All agents", counted, by_call, not_answered)]
    for agent_type, label in GROUPS:
        if agent_type is None and not by_type.get(None):
            continue
        summaries.append(_band_summary(label, by_type.get(agent_type, []), by_call, None))
    return ScoringView(has_data=True, summaries=summaries, **base)


def _order(call_id: str) -> str:
    """Stable pseudo-random order key for a call (same on every run and machine)."""
    return hashlib.sha256(call_id.encode()).hexdigest()


def _allocate(available: dict[str, int], size: int) -> dict[str, int]:
    """Split the sample size across bands as evenly as possible, refilling short bands.

    Args:
        available: Eligible calls per band.
        size: Total to pick.

    Returns:
        How many calls to take from each band.
    """
    take = {band: 0 for band in BANDS}
    active = [band for band in BANDS if available.get(band, 0) > 0]
    remaining = min(size, sum(available.values()))
    while active and remaining > 0:
        share, extra = divmod(remaining, len(active))
        wants = {band: share + (1 if i < extra else 0) for i, band in enumerate(active)}
        short = [band for band in active if available[band] - take[band] < wants[band]]
        if not short:
            for band in active:
                take[band] += wants[band]
            break
        for band in short:
            remaining -= available[band] - take[band]
            take[band] = available[band]
            active.remove(band)
    return take


def judge_sample(
    calls: list[Call],
    conversations: list[Conversation],
    agents: list[dict[str, Any]],
    size: int = SAMPLE_SIZE,
    min_ai: int = MIN_AI_CALLS,
) -> list[JudgeSampleItem]:
    """Pick the calls for the AI judge (FR-218).

    Latest version of each answered call that has a conversation; about a third per rule band
    (refilled from other bands when one runs short); at least min_ai AI-agent calls when that
    many exist, swapped in within the same band so the balance holds; deterministic for the
    same data.

    Args:
        calls: Every stored call version.
        conversations: Every stored conversation.
        agents: Every stored agent.
        size: Calls to pick (100).
        min_ai: AI-agent calls to include when available (20).

    Returns:
        The sample, ordered by a stable hash of call_id.
    """
    by_call = {c["call_id"]: c for c in conversations}
    types = {a["agent_id"]: a["type"] for a in agents}
    pools: dict[str, list[JudgeSampleItem]] = {band: [] for band in BANDS}
    for call in latest_versions(calls):
        conversation = by_call.get(call["call_id"])
        if not call["answered"] or conversation is None:
            continue
        band = rule_band(call, conversation)
        pools[band].append(JudgeSampleItem(call_id=call["call_id"], updated_at=call["updated_at"],
                                           rule_band=band,
                                           agent_type=types.get(call.get("agent_id"))))
    for pool in pools.values():
        pool.sort(key=lambda item: _order(item.call_id))

    take = _allocate({band: len(pool) for band, pool in pools.items()}, size)
    chosen = {band: pools[band][:take[band]] for band in BANDS}
    spare_ai = sorted((item for band in BANDS for item in pools[band][take[band]:]
                       if item.agent_type == "ai"), key=lambda item: _order(item.call_id))
    ai_count = sum(item.agent_type == "ai" for band in BANDS for item in chosen[band])
    for candidate in spare_ai:
        if ai_count >= min_ai:
            break
        band_items = chosen[candidate.rule_band]
        swap = next((i for i in range(len(band_items) - 1, -1, -1)
                     if band_items[i].agent_type != "ai"), None)
        if swap is None:
            continue
        band_items[swap] = candidate
        ai_count += 1
    return sorted((item for band in BANDS for item in chosen[band]),
                  key=lambda item: _order(item.call_id))
