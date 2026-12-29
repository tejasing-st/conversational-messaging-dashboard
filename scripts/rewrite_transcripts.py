"""Rewrite a fixed pick of sample transcripts once with the AI model (spec 3 FR-206, research R2).

Picks every 30th answered sample call in call_id order, sends each one's steps, outcome,
objection flag and current transcript to the AI service's POST /ai/rewrites, and writes the
returned transcripts back into sample-data/conversations.csv. Only the transcript column
changes: steps and objection_raised are written back exactly as read. Items the service did not
rewrite keep their original text. Cost is logged by the AI service (GET /ai/cost-log).

This is a one-off, paid step: the result is committed, so normal runs never repeat it. It needs
the AI service running with ANTHROPIC_API_KEY set in .env.

Usage (from the repository root):
    python3 scripts/rewrite_transcripts.py            # rewrite and save
    python3 scripts/rewrite_transcripts.py --dry-run  # only show which calls would be sent
"""

import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALLS_CSV = ROOT / "sample-data" / "calls.csv"
CONVERSATIONS_CSV = ROOT / "sample-data" / "conversations.csv"
COLUMNS = ["call_id", "steps", "objection_raised", "transcript"]
EVERY = 30
BATCH = 100
TIMEOUT_SECONDS = 900


def latest_outcomes(calls_csv: Path) -> dict[str, str | None]:
    """Outcome of the latest version of each call.

    Args:
        calls_csv: Path to calls.csv.

    Returns:
        call_id → outcome code (None when empty).
    """
    latest: dict[str, dict] = {}
    with calls_csv.open(newline="") as fh:
        for row in csv.DictReader(fh):
            current = latest.get(row["call_id"])
            if current is None or row["updated_at"] > current["updated_at"]:
                latest[row["call_id"]] = row
    return {cid: (row["outcome"] or None) for cid, row in latest.items()}


def pick(rows: list[dict]) -> list[dict]:
    """Every 30th conversation in call_id order (conversations exist for answered calls only).

    Args:
        rows: Conversation rows.

    Returns:
        The picked rows.
    """
    ordered = sorted(rows, key=lambda r: r["call_id"])
    return [row for index, row in enumerate(ordered) if index % EVERY == 0]


def to_item(row: dict, outcomes: dict[str, str | None]) -> dict:
    """Build one RewriteItem for the AI service.

    Args:
        row: The conversation row.
        outcomes: Latest outcome by call_id.

    Returns:
        The request item.
    """
    return {
        "call_id": row["call_id"],
        "steps": row["steps"].split("|") if row["steps"] else [],
        "outcome": outcomes.get(row["call_id"]),
        "objection_raised": row["objection_raised"] == "true",
        "transcript": row["transcript"],
    }


def post_rewrites(ai_url: str, items: list[dict]) -> dict:
    """Send one batch to POST /ai/rewrites.

    Args:
        ai_url: Base URL of the AI service.
        items: Up to 120 request items.

    Returns:
        The RewriteResult body.

    Raises:
        SystemExit: When the service refuses or cannot be reached.
    """
    request = urllib.request.Request(
        f"{ai_url}/ai/rewrites",
        data=json.dumps({"items": items}).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        raise SystemExit(f"AI service answered {error.code}: {error.read().decode()}") from error
    except urllib.error.URLError as error:
        raise SystemExit(f"Could not reach the AI service at {ai_url}: {error.reason}") from error


def main() -> None:
    """Pick, rewrite and save; print counts and cost."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="only list the picked calls")
    args = parser.parse_args()

    with CONVERSATIONS_CSV.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    picked = pick(rows)
    print(f"Picked {len(picked)} of {len(rows)} conversations (every {EVERY}th by call_id).")
    if args.dry_run:
        print(", ".join(row["call_id"] for row in picked))
        return

    outcomes = latest_outcomes(CALLS_CSV)
    ai_url = os.environ.get("AI_URL", "http://localhost:8003").rstrip("/")
    new_text: dict[str, str] = {}
    cost = 0.0
    statuses: dict[str, int] = {}
    for start in range(0, len(picked), BATCH):
        batch = [to_item(row, outcomes) for row in picked[start:start + BATCH]]
        result = post_rewrites(ai_url, batch)
        cost += result["cost_usd"]
        for item in result["results"]:
            statuses[item["status"]] = statuses.get(item["status"], 0) + 1
            if item["status"] == "rewritten":
                new_text[item["call_id"]] = item["transcript"]
            else:
                print(f"  {item['call_id']}: {item['status']} ({item['reason']})")
        if result.get("message"):
            print(result["message"])
            break

    for row in rows:
        if row["call_id"] in new_text:
            row["transcript"] = new_text[row["call_id"]]
    with CONVERSATIONS_CSV.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Statuses: {statuses}")
    print(f"Saved {len(new_text)} rewritten transcripts to "
          f"{CONVERSATIONS_CSV.relative_to(ROOT)}. Cost: ${cost:.4f}")
    if len(new_text) < len(picked):
        sys.exit(1)


if __name__ == "__main__":
    main()
