"""Independent reference calculation of the Agents page over sample-data/*.csv (spec 3 SC-201).

Plain code that reads the CSV files with the csv module and imports nothing from the analytics
package. It follows the spec text (FR-202, FR-207, FR-215) directly.
"""

import csv
from pathlib import Path

SAMPLE = Path(__file__).resolve().parents[3] / "sample-data"


def read(name: str) -> list[dict[str, str]]:
    """Read one sample CSV file as text rows."""
    with open(SAMPLE / name, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def pick(calls: list[dict[str, str]], mode: str) -> list[dict[str, str]]:
    """Return every row (all) or the newest row per call_id (latest; ISO 'Z' text sorts)."""
    if mode == "all":
        return calls
    newest: dict[str, dict[str, str]] = {}
    for row in calls:
        if row["call_id"] not in newest or row["updated_at"] > newest[row["call_id"]]["updated_at"]:
            newest[row["call_id"]] = row
    return list(newest.values())


def band(outcome: str, conversation: dict[str, str] | None) -> str:
    """Rule band from the spec text: Good / OK / Poor, or 'none' with no conversation."""
    if conversation is None:
        return "none"
    steps = conversation["steps"].split("|")
    required = ["identify_need", "qualify", "offer_booking"]
    if conversation["objection_raised"] == "true":
        required.append("handle_objection")
    have = len([s for s in required if s in steps])
    if outcome in ("booked", "qualified_lead") and have == len(required):
        return "Good"
    if have >= 2 or outcome == "qualified_lead":
        return "OK"
    return "Poor"


def tally(rows: list[dict[str, str]], conversations: dict[str, dict[str, str]]) -> dict:
    """Count what each rate needs for a set of answered rows."""
    out = {"answered": len(rows), "booked": 0, "leads": 0, "not_qualified": 0, "missing": 0,
           "Good": 0, "OK": 0, "Poor": 0, "none": 0}
    for row in rows:
        outcome = row["outcome"]
        out["booked"] += outcome == "booked"
        out["leads"] += outcome in ("booked", "qualified_lead")
        out["not_qualified"] += outcome == "not_qualified"
        out["missing"] += outcome == ""
        out[band(outcome, conversations.get(row["call_id"]))] += 1
    return out


def reference(mode: str) -> dict:
    """Group and per-agent tallies for the sample data in a version mode.

    Returns:
        {"groups": {"Human agents"|"AI agents"|"Type unknown": tally},
         "agents": {agent_id: tally}}
    """
    types = {a["agent_id"]: a["type"] for a in read("agents.csv")}
    conversations = {c["call_id"]: c for c in read("conversations.csv")}
    answered = [r for r in pick(read("calls.csv"), mode) if r["answered"] == "true"]
    labels = {"human": "Human agents", "ai": "AI agents"}
    groups: dict[str, list] = {"Human agents": [], "AI agents": [], "Type unknown": []}
    per_agent: dict[str, list] = {}
    for row in answered:
        groups[labels.get(types.get(row["agent_id"], ""), "Type unknown")].append(row)
        per_agent.setdefault(row["agent_id"], []).append(row)
    return {
        "groups": {k: tally(v, conversations) for k, v in groups.items()},
        "agents": {k: tally(v, conversations) for k, v in per_agent.items()},
    }
