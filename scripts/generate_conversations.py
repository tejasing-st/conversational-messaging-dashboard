"""Generate sample-data/conversations.csv from sample-data/calls.csv (spec 3 research R11).

One row per answered sample call (latest version of each call_id). Each call's random choices
come from a seed derived from its call_id, so the output is the same on every run. Steps fit
the outcome, about 40% of calls raise an objection, and some calls deliberately miss a key
step so Good, OK and Poor all occur. Transcripts are built from short per-step templates.

Usage:
    python3 scripts/generate_conversations.py
"""

import csv
import hashlib
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALLS_CSV = ROOT / "sample-data" / "calls.csv"
OUT_CSV = ROOT / "sample-data" / "conversations.csv"
COLUMNS = ["call_id", "steps", "objection_raised", "transcript"]

OBJECTION_SHARE = 0.40

# Short template lines for each step; one is picked per call.
TEMPLATES: dict[str, list[str]] = {
    "greeting": [
        "Agent: Thanks for calling, how can I help today?",
        "Agent: Hi, you've reached the service desk. What can I do for you?",
    ],
    "identify_need": [
        "Caller: My AC stopped cooling last night. Agent: Sorry to hear that, let's get it sorted.",
        "Caller: The water heater is leaking. Agent: Got it, a leaking water heater.",
        "Caller: I'd like a furnace tune-up. Agent: Sure, a seasonal tune-up.",
    ],
    "qualify": [
        "Agent: Is the home in our service area, and do you own it? Caller: Yes to both.",
        "Agent: How old is the unit, roughly? Caller: About ten years.",
    ],
    "quote_price": [
        "Agent: The diagnostic visit is $89, credited toward any repair.",
        "Agent: A standard tune-up runs $129.",
    ],
    "handle_objection": [
        "Caller: That's more than I expected. Agent: I understand; the fee covers a full check "
        "and goes toward the repair.",
        "Caller: I need to check with my partner. Agent: Of course, I can hold a slot for you.",
    ],
    "confirm_details": [
        "Agent: Let me confirm your address and the best number to reach you.",
        "Agent: Can I confirm the address on file? Caller: Yes, that's right.",
    ],
    "offer_booking": [
        "Agent: I have a technician free tomorrow morning, shall I book it?",
        "Agent: We can come out this afternoon between 2 and 4. Would that work?",
    ],
    "wrap_up": [
        "Agent: You're all set. Thanks for calling!",
        "Agent: Thanks for your time, have a good day.",
    ],
}

STEP_ORDER = [
    "greeting", "identify_need", "qualify", "quote_price",
    "handle_objection", "confirm_details", "offer_booking", "wrap_up",
]


def _rng(call_id: str) -> random.Random:
    """Return a random generator seeded from the call ID (stable across runs and machines)."""
    seed = int(hashlib.sha256(call_id.encode()).hexdigest()[:16], 16)
    return random.Random(seed)


def latest_answered_calls(calls_csv: Path) -> list[dict[str, str]]:
    """Read the latest version of each call and keep the answered ones, sorted by call_id.

    Args:
        calls_csv: Path to calls.csv.

    Returns:
        One row per answered call.
    """
    latest: dict[str, dict[str, str]] = {}
    with calls_csv.open(newline="") as fh:
        for row in csv.DictReader(fh):
            current = latest.get(row["call_id"])
            if current is None or row["updated_at"] > current["updated_at"]:
                latest[row["call_id"]] = row
    return [latest[cid] for cid in sorted(latest) if latest[cid]["answered"] == "true"]


def choose_steps(outcome: str, objection: bool, rng: random.Random) -> list[str]:
    """Pick the conversation steps for one call so they fit its outcome.

    Args:
        outcome: The call's outcome ("" when empty).
        objection: Whether the caller raised an objection.
        rng: The call's random generator.

    Returns:
        Steps in conversation order.
    """
    steps = {"greeting", "wrap_up"}
    if outcome == "booked":
        steps |= {"identify_need", "qualify", "confirm_details", "offer_booking"}
        if rng.random() < 0.6:
            steps.add("quote_price")
        if rng.random() < 0.15:  # a rushed booking that skipped a key step
            steps.discard(rng.choice(["identify_need", "qualify"]))
        if rng.random() < 0.04:  # booked with almost no discovery
            steps -= {"identify_need", "qualify"}
    elif outcome == "qualified_lead":
        steps |= {"identify_need", "qualify"}
        if rng.random() < 0.5:
            steps.add("quote_price")
        if rng.random() < 0.5:
            steps.add("offer_booking")
    elif outcome == "not_qualified":
        steps.add("identify_need")
        if rng.random() < 0.4:
            steps.add("qualify")
        if rng.random() < 0.15:
            steps.add("quote_price")
    else:  # empty outcome: short, unclear calls
        if rng.random() < 0.6:
            steps.add("identify_need")
        if rng.random() < 0.3:
            steps.add("qualify")
    if objection and rng.random() < 0.8:
        steps.add("handle_objection")
    return [step for step in STEP_ORDER if step in steps]


def build_transcript(steps: list[str], rng: random.Random) -> str:
    """Join one template line per step into a short transcript.

    Args:
        steps: The call's steps in order.
        rng: The call's random generator.

    Returns:
        The transcript text.
    """
    return " ".join(rng.choice(TEMPLATES[step]) for step in steps)


def build_rows(calls_csv: Path = CALLS_CSV) -> list[dict[str, str]]:
    """Build the conversations.csv rows for every answered call.

    Args:
        calls_csv: Path to calls.csv.

    Returns:
        Rows with call_id, steps ('|'-joined), objection_raised ("true"/"false"), transcript.
    """
    rows = []
    for call in latest_answered_calls(calls_csv):
        rng = _rng(call["call_id"])
        objection = rng.random() < OBJECTION_SHARE
        steps = choose_steps(call["outcome"], objection, rng)
        rows.append({
            "call_id": call["call_id"],
            "steps": "|".join(steps),
            "objection_raised": "true" if objection else "false",
            "transcript": build_transcript(steps, rng),
        })
    return rows


def main() -> None:
    """Write sample-data/conversations.csv."""
    rows = build_rows()
    with OUT_CSV.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} conversations to {OUT_CSV.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
