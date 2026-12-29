"""Call history: every version of one call with changed fields (spec FR-019).

Owner decisions: fields are sent display-ready (plain labels as keys in a fixed order, display
text as values) so the UI only renders them; an empty outcome shows "Unknown / not yet
classified", an empty campaign "No campaign", and other empty values "—". A field counts as
changed when its stored value differs from the previous version; the update time itself is not
a field.
"""

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from analytics.metrics import OUTCOMES, UNKNOWN_OUTCOME, campaign_label
from analytics.models import CallHistory, CallVersionView

UNKNOWN_LOCATION = "Unknown location"
EMPTY = "—"

# Display names for marketing channels (spec FR-020a).
CHANNEL_LABELS = {
    "paid_search": "Paid search", "social": "Social", "display": "Display",
    "organic": "Organic", "direct": "Direct", "referral": "Referral",
}
OUTCOME_LABELS = {code: label for code, label in OUTCOMES if code}

Call = dict[str, Any]


def _when(text: str) -> datetime:
    """Parse an ISO 8601 timestamp as UTC (a value without a zone is taken as UTC).

    Args:
        text: Timestamp text.

    Returns:
        The UTC datetime.
    """
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_timestamp(text: str) -> str:
    """Format a timestamp for display, e.g. "Oct 12, 2026 22:01:06 UTC".

    Args:
        text: ISO 8601 timestamp.

    Returns:
        The display text.
    """
    when = _when(text)
    return f"{when:%b} {when.day}, {when:%Y %H:%M:%S} UTC"


def _money(value: float | None) -> str:
    """Format US dollars with 2 decimals, or a dash when empty (FR-020b).

    Args:
        value: Amount in dollars.

    Returns:
        Text such as "$1,234.50".
    """
    return EMPTY if value is None else f"${value:,.2f}"


def _duration(seconds: int) -> str:
    """Format seconds as minutes and seconds, e.g. "5m 14s" (FR-020b).

    Args:
        seconds: Whole seconds.

    Returns:
        The display text.
    """
    return f"{seconds // 60}m {seconds % 60}s"


# (label, stored field compared for changes, display function) in display order.
_FIELDS: list[tuple[str, str, Callable[[Call, dict, dict], str]]] = [
    ("Start time", "started_at", lambda c, _cn, _ln: format_timestamp(c["started_at"])),
    ("End time", "ended_at", lambda c, _cn, _ln: format_timestamp(c["ended_at"])),
    ("Duration", "duration_seconds", lambda c, _cn, _ln: _duration(c["duration_seconds"])),
    ("Caller (anonymised)", "caller_number_hash", lambda c, _cn, _ln: c["caller_number_hash"]),
    ("Tracking number", "tracking_number", lambda c, _cn, _ln: c["tracking_number"]),
    ("Campaign", "campaign_id", lambda c, cn, _ln: campaign_label(c.get("campaign_id"), cn)),
    ("Marketing channel", "marketing_channel",
     lambda c, _cn, _ln: CHANNEL_LABELS.get(c["marketing_channel"], c["marketing_channel"])),
    ("Location", "location_id",
     lambda c, _cn, ln: ln.get(c["location_id"], UNKNOWN_LOCATION)),
    ("Answered", "answered", lambda c, _cn, _ln: "Yes" if c["answered"] else "No"),
    ("Outcome", "outcome",
     lambda c, _cn, _ln: OUTCOME_LABELS.get(c.get("outcome") or "", UNKNOWN_OUTCOME)),
    ("Revenue", "revenue_usd", lambda c, _cn, _ln: _money(c.get("revenue_usd"))),
    ("Agent", "agent_id", lambda c, _cn, _ln: c.get("agent_id") or EMPTY),
]

FIELD_ORDER = [label for label, _, _ in _FIELDS]


def _stored(call: Call, name: str) -> Any:
    """Read a stored value for change comparison, treating empty text as missing.

    Args:
        call: A call version.
        name: Stored field name.

    Returns:
        The value, or None when empty.
    """
    value = call.get(name)
    return None if value == "" else value


def build_history(
    call_id: str,
    calls: list[Call],
    campaigns: list[dict[str, Any]],
    locations: list[dict[str, Any]],
    has_conversation: bool = False,
    agents: list[dict[str, Any]] | None = None,
) -> CallHistory | None:
    """Build the history of one call.

    Args:
        call_id: The call ID typed by the marketer (matched exactly).
        calls: Every stored call version.
        campaigns: Currently loaded campaigns (for names).
        locations: Currently loaded locations (for names).
        has_conversation: Whether conversation data exists for the call (spec 4).
        agents: Currently loaded agents (for names). The Agent field shows the agent's name,
            or the agent ID when no agents file is loaded or the agent has no name (FR-020).

    Returns:
        The call's versions in update-time order with display-ready fields and changed-field
        labels, or None if no version has this call ID.
    """
    versions = sorted((c for c in calls if c["call_id"] == call_id),
                      key=lambda c: _when(c["updated_at"]))
    if not versions:
        return None
    campaign_names = {c["campaign_id"]: c["name"] for c in campaigns}
    location_names = {loc["location_id"]: loc["name"] for loc in locations}
    agent_names = {a["agent_id"]: a["name"] for a in agents or [] if a.get("name")}

    views: list[CallVersionView] = []
    previous: Call | None = None
    for call in versions:
        fields = {label: show(call, campaign_names, location_names)
                  for label, _, show in _FIELDS}
        if call.get("agent_id") in agent_names:
            fields["Agent"] = agent_names[call["agent_id"]]
        changed = [] if previous is None else [
            label for label, name, _ in _FIELDS
            if _stored(call, name) != _stored(previous, name)
        ]
        views.append(CallVersionView(updated_at=call["updated_at"], fields=fields,
                                     changed_fields=changed))
        previous = call
    return CallHistory(call_id=call_id, versions=views, has_conversation=has_conversation)

