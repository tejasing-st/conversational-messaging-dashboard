"""Agents view: human vs AI agent groups and the agent table (spec 3 FR-207 to FR-209).

Pure functions over call versions, conversations, agents and locations as Ingestion returns
them. Every rate is out of the group's answered calls and carries a confidence badge from those
calls (research R6). Calls that were not answered have no agent, so they are not in this view;
the Scoring page counts them as "Not answered". Answered calls with no agent ID are counted in
Type unknown and shown as a "No agent recorded" row.
"""

from collections import defaultdict
from typing import Any

from analytics.confidence import figure_with_confidence
from analytics.metrics import latest_versions
from analytics.models import AgentGroupSummary, AgentRow, AgentsView, VersionMode
from analytics.scoring import BAND_GOOD, BAND_OK, BAND_POOR, NO_CONVERSATION, rule_band

HUMAN = "human"
AI = "ai"
TYPE_LABELS = {HUMAN: "Human", AI: "AI", None: "Type unknown"}
GROUP_LABELS = {HUMAN: "Human agents", AI: "AI agents", None: "Type unknown"}
UNKNOWN_LOCATION = "Unknown location"
AGENTS_FILE_NOTE = "Upload an agents file to compare human and AI agents."
EMPTY_MESSAGE = "No calls loaded yet. Upload a calls file to see agents."
CAPTION = ("Every rate is out of answered calls. Good, OK and Poor come from the scoring rules; "
           "answered calls with no conversation data are shown separately.")
DENOMINATOR = "answered calls"
NO_ANSWERED_NOTE = "No answered calls yet"
NO_AGENT_LABEL = "No agent recorded"

Row = dict[str, Any]


def calls_for_mode(calls: list[Row], version_mode: VersionMode) -> list[Row]:
    """Return the call versions counted in a version mode.

    Args:
        calls: Every stored call version.
        version_mode: latest (one per call) or all.

    Returns:
        The counted call versions.
    """
    return latest_versions(calls) if version_mode == VersionMode.latest else list(calls)


def _rates(answered_calls: list[Row], conversations: dict[str, Row]) -> dict[str, Any]:
    """Compute the shared rate fields for a set of answered calls.

    Args:
        answered_calls: The group's answered call versions.
        conversations: Conversations by call_id.

    Returns:
        Keyword arguments for AgentRates.
    """
    answered = len(answered_calls)
    outcomes = [c.get("outcome") for c in answered_calls]
    bands = [rule_band(c, conversations.get(c["call_id"])) for c in answered_calls]
    missing = sum(o is None for o in outcomes)

    def fig(numerator: int) -> Any:
        """Divide by answered calls and attach this row's confidence."""
        return figure_with_confidence(numerator, answered, DENOMINATOR, NO_ANSWERED_NOTE,
                                      answered, missing)

    return {
        "answered": answered,
        "booking_rate": fig(outcomes.count("booked")),
        "lead_rate": fig(outcomes.count("booked") + outcomes.count("qualified_lead")),
        "non_lead_share": fig(outcomes.count("not_qualified")),
        "good_share": fig(bands.count(BAND_GOOD)),
        "ok_share": fig(bands.count(BAND_OK)),
        "poor_share": fig(bands.count(BAND_POOR)),
        "no_conversation_share": fig(bands.count(NO_CONVERSATION)),
    }


def compute_agents_view(
    calls: list[Row],
    conversations: list[Row],
    agents: list[Row],
    locations: list[Row],
    version_mode: VersionMode,
) -> AgentsView:
    """Build the Agents page.

    Args:
        calls: Every stored call version.
        conversations: Every stored conversation.
        agents: Every stored agent (empty when no agents file is loaded).
        locations: Every stored location (for location names).
        version_mode: Which call versions to count.

    Returns:
        Groups (Human, AI, and Type unknown when any exist) and one row per agent, sorted by
        answered calls high to low, then label.
    """
    agents_loaded = bool(agents)
    note = None if agents_loaded else AGENTS_FILE_NOTE
    counted = calls_for_mode(calls, version_mode)
    if not counted:
        return AgentsView(version_mode=version_mode, has_data=False, empty_message=EMPTY_MESSAGE,
                          agents_file_loaded=agents_loaded, note=note, groups=[], rows=[],
                          caption=CAPTION)

    agent_info = {a["agent_id"]: a for a in agents}
    location_names = {loc["location_id"]: loc["name"] for loc in locations}
    by_conversation = {c["call_id"]: c for c in conversations}
    by_agent: dict[str, list[Row]] = defaultdict(list)
    no_agent: list[Row] = []
    for call in counted:
        if call["answered"]:
            if call.get("agent_id"):
                by_agent[call["agent_id"]].append(call)
            else:
                no_agent.append(call)
    agent_ids = set(by_agent) | set(agent_info)

    rows: list[AgentRow] = []
    by_type: dict[str | None, list[Row]] = defaultdict(list)
    agents_by_type: dict[str | None, int] = defaultdict(int)
    for agent_id in agent_ids:
        info = agent_info.get(agent_id, {})
        agent_type = info.get("type")
        agent_calls = by_agent.get(agent_id, [])
        by_type[agent_type].extend(agent_calls)
        agents_by_type[agent_type] += 1
        names = {location_names.get(c["location_id"], UNKNOWN_LOCATION) for c in agent_calls}
        rows.append(AgentRow(
            agent_id=agent_id, label=info.get("name") or agent_id,
            type_label=TYPE_LABELS[agent_type], locations=sorted(names),
            **_rates(agent_calls, by_conversation),
        ))
    if no_agent:
        # Answered calls with no agent stay in every denominator (FR-232): they join Type
        # unknown and get their own row, so rows add up to all answered calls (SC-202).
        by_type[None].extend(no_agent)
        names = {location_names.get(c["location_id"], UNKNOWN_LOCATION) for c in no_agent}
        rows.append(AgentRow(
            agent_id="", label=NO_AGENT_LABEL, type_label=TYPE_LABELS[None],
            locations=sorted(names), **_rates(no_agent, by_conversation),
        ))
    rows.sort(key=lambda r: (-r.answered, r.label.casefold(), r.agent_id))

    has_unknown = agents_by_type.get(None) or no_agent
    group_types: list[str | None] = [HUMAN, AI] + ([None] if has_unknown else [])
    groups = [
        AgentGroupSummary(label=GROUP_LABELS[t], agents=agents_by_type.get(t, 0),
                          **_rates(by_type.get(t, []), by_conversation))
        for t in group_types
    ]
    return AgentsView(version_mode=version_mode, has_data=True, agents_file_loaded=agents_loaded,
                      note=note, groups=groups, rows=rows, caption=CAPTION)
