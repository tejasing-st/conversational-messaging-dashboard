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


def paths_reference(mode: str, agent_type: str = "all", min_calls: int = 30) -> dict:
    """Path rows and step with/without tallies for the sample data (FR-210 to FR-213).

    Returns:
        {"answered", "booked", "paths": {"g|i|...": (calls, booked)}, "other": (calls, booked),
         "none": (calls, booked), "steps": {step: ((with_calls, with_booked),
         (without_calls, without_booked))}}
    """
    types = {a["agent_id"]: a["type"] for a in read("agents.csv")}
    conversations = {c["call_id"]: c for c in read("conversations.csv")}
    answered = [r for r in pick(read("calls.csv"), mode) if r["answered"] == "true"]
    if agent_type != "all":
        answered = [r for r in answered if types.get(r["agent_id"]) == agent_type]
    by_path: dict[str, list] = {}
    none = [0, 0]
    for row in answered:
        conv = conversations.get(row["call_id"])
        if conv is None:
            none[0] += 1
            none[1] += row["outcome"] == "booked"
        else:
            by_path.setdefault(conv["steps"], []).append(row["outcome"] == "booked")
    paths, other = {}, [0, 0]
    for steps, booked in by_path.items():
        if len(booked) >= min_calls:
            paths[steps] = (len(booked), sum(booked))
        else:
            other[0] += len(booked)
            other[1] += sum(booked)
    steps_out = {}
    for step in ["greeting", "identify_need", "qualify", "quote_price", "handle_objection",
                 "confirm_details", "offer_booking", "wrap_up"]:
        w, wo = [0, 0], [0, 0]
        for row in answered:
            conv = conversations.get(row["call_id"])
            if conv is None:
                continue
            bucket = w if step in conv["steps"].split("|") else wo
            bucket[0] += 1
            bucket[1] += row["outcome"] == "booked"
        steps_out[step] = (tuple(w), tuple(wo))
    return {"answered": len(answered), "booked": sum(r["outcome"] == "booked" for r in answered),
            "paths": paths, "other": tuple(other), "none": tuple(none), "steps": steps_out}


def scoring_reference(mode: str) -> dict:
    """Band tallies for all answered calls plus the Not answered count (FR-216).

    Returns:
        {"all": tally, "Human agents": tally, "AI agents": tally, "not_answered": int}
    """
    conversations = {c["call_id"]: c for c in read("conversations.csv")}
    rows = pick(read("calls.csv"), mode)
    answered = [r for r in rows if r["answered"] == "true"]
    groups = reference(mode)["groups"]
    return {"all": tally(answered, conversations), "Human agents": groups["Human agents"],
            "AI agents": groups["AI agents"],
            "not_answered": sum(r["answered"] != "true" for r in rows)}
