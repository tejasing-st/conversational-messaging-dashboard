"""Paths view: which step sequences lead to bookings (spec 3 FR-210 to FR-214).

Pure functions over call versions, conversations and agents as Ingestion returns them. A
call's path is its steps in order. Paths with at least MIN_CALLS answered calls get their own
row; the rest are grouped as "Other paths", and answered calls with no conversation as "No
conversation data", so row calls add up to all answered calls (FR-212).
"""

from collections import defaultdict
from typing import Any

from analytics.agents import calls_for_mode
from analytics.confidence import figure_with_confidence
from analytics.models import (
    AgentTypeFilter,
    Figure,
    PathKind,
    PathRow,
    PathsView,
    StepRow,
    VersionMode,
)
from analytics.scoring import STEP_NAMES, STEPS

MIN_CALLS = 30
OTHER_PATHS = "Other paths"
NO_CONVERSATION = "No conversation data"
ARROW = " → "
EMPTY_MESSAGE = "No calls loaded yet. Upload a calls file to see paths."
CAPTION = (f"Booking rate = booked ÷ answered calls. Paths with fewer than {MIN_CALLS} answered "
           "calls are combined into Other paths.")
DENOMINATOR = "answered calls"
NO_CALLS_NOTE = "No answered calls yet"

Row = dict[str, Any]


def _rate(calls: list[Row], label: str = DENOMINATOR) -> Figure:
    """Booking rate over a set of answered calls, with confidence from those calls."""
    booked = sum(c.get("outcome") == "booked" for c in calls)
    missing = sum(c.get("outcome") is None for c in calls)
    return figure_with_confidence(booked, len(calls), label, NO_CALLS_NOTE, len(calls), missing)


def _points(rate: Figure, overall: Figure) -> float | None:
    """Difference of two rates in percentage points, or None when either is empty."""
    if rate.value is None or overall.value is None:
        return None
    return (rate.value - overall.value) * 100


def _filter_calls(answered: list[Row], agents: list[Row], agent_type: AgentTypeFilter) -> list[Row]:
    """Keep the answered calls of the chosen agent type (all keeps every call)."""
    if agent_type == AgentTypeFilter.all:
        return answered
    types = {a["agent_id"]: a["type"] for a in agents}
    return [c for c in answered if types.get(c.get("agent_id")) == agent_type.value]


def compute_paths_view(
    calls: list[Row],
    conversations: list[Row],
    agents: list[Row],
    version_mode: VersionMode,
    agent_type: AgentTypeFilter,
    min_calls: int = MIN_CALLS,
) -> PathsView:
    """Build the Paths page.

    Args:
        calls: Every stored call version.
        conversations: Every stored conversation.
        agents: Every stored agent (for the agent-type filter).
        version_mode: Which call versions to count.
        agent_type: all, human or ai.
        min_calls: Answered calls a path needs for its own row (30 on the page).

    Returns:
        Path rows sorted by booking rate high to low, then calls, then label, with Other paths
        and No conversation data last; and one with/without row per step.
    """
    agent_type = AgentTypeFilter(agent_type)
    base = {"version_mode": version_mode, "agent_type": agent_type,
            "conversations_loaded": bool(conversations), "min_calls": min_calls,
            "caption": CAPTION}
    counted = calls_for_mode(calls, version_mode)
    if not counted:
        return PathsView(has_data=False, empty_message=EMPTY_MESSAGE, paths=[], steps=[], **base)

    by_call = {c["call_id"]: c for c in conversations}
    answered = _filter_calls([c for c in counted if c["answered"]], agents, agent_type)
    overall = _rate(answered)

    groups: dict[tuple[str, ...], list[Row]] = defaultdict(list)
    no_conversation: list[Row] = []
    for call in answered:
        conversation = by_call.get(call["call_id"])
        if conversation is None:
            no_conversation.append(call)
        else:
            groups[tuple(conversation["steps"])].append(call)

    rows: list[PathRow] = []
    other: list[Row] = []
    for steps, path_calls in groups.items():
        if len(path_calls) < min_calls:
            other.extend(path_calls)
            continue
        names = [STEP_NAMES.get(s, s) for s in steps]
        rate = _rate(path_calls)
        rows.append(PathRow(kind=PathKind.path, label=ARROW.join(names), steps=names,
                            answered=len(path_calls), bookings=int(rate.numerator or 0),
                            booking_rate=rate, difference_points=_points(rate, overall)))
    rows.sort(key=lambda r: (-(r.booking_rate.value or 0.0), -r.answered, r.label))
    if other:
        rate = _rate(other)
        rows.append(PathRow(kind=PathKind.other_paths, label=OTHER_PATHS, steps=[],
                            answered=len(other), bookings=int(rate.numerator or 0),
                            booking_rate=rate, difference_points=_points(rate, overall)))
    if no_conversation:
        rate = _rate(no_conversation)
        rows.append(PathRow(kind=PathKind.no_conversation, label=NO_CONVERSATION, steps=[],
                            answered=len(no_conversation), bookings=int(rate.numerator or 0),
                            booking_rate=rate, difference_points=None))

    with_conversation = [c for c in answered if c["call_id"] in by_call]
    step_rows = []
    for code, name in STEPS:
        has = [c for c in with_conversation if code in by_call[c["call_id"]]["steps"]]
        lacks = [c for c in with_conversation if code not in by_call[c["call_id"]]["steps"]]
        step_rows.append(StepRow(
            step=name,
            with_step=_rate(has, "answered calls with this step"),
            without_step=_rate(lacks, "answered calls without this step"),
        ))
    return PathsView(has_data=True, overall_booking_rate=overall, paths=rows, steps=step_rows,
                     **base)
