#!/usr/bin/env python3
"""Check how well the AI reads the 20-question set (spec 4 T068; SC-301).

Posts each question in services/ai/tests/question_set.json to the running AI service
(`POST /ai/questions`, latest version mode) and compares the reading with the expected one.
This makes real, paid model calls the first time; repeats on unchanged data are free because
readings are saved. Standard library only.

Comparison: status must match. For answered questions the metric, grouping and version mode
must match, each filter list must hold the same keys (unlisted filters must be empty), dates
must match (unlisted dates must be empty), and sort is checked only when the set lists it.

Environment:
    AI_URL: Base URL of the AI service (default http://localhost:8003).
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SET_PATH = Path(__file__).resolve().parents[1] / "services" / "ai" / "tests" / "question_set.json"
LIST_FIELDS = ("campaigns", "channels", "locations", "agent_types", "outcomes")
TIMEOUT_SECONDS = 90


def ask(base: str, question: str) -> dict:
    """POST one question and return the decoded QuestionResult."""
    body = json.dumps({"question": question, "version_mode": "latest"}).encode()
    request = urllib.request.Request(f"{base}/ai/questions", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read())


def differences(expect: dict, result: dict) -> list[str]:
    """Plain list of what differs between the expected and the actual reading."""
    if result.get("status") != expect["status"]:
        return [f"status {result.get('status')} != {expect['status']}"]
    if expect["status"] != "answered":
        return []
    got = result.get("structured") or {}
    want_filters = expect.get("filters", {})
    got_filters = got.get("filters") or {}
    diffs = []
    for key in ("metric", "group_by"):
        if got.get(key) != expect[key]:
            diffs.append(f"{key} {got.get(key)} != {expect[key]}")
    if got.get("version_mode") != expect.get("version_mode", "latest"):
        diffs.append(f"version_mode {got.get('version_mode')}")
    if "sort" in expect and got.get("sort") != expect["sort"]:
        diffs.append(f"sort {got.get('sort')} != {expect['sort']}")
    for field in LIST_FIELDS:
        if sorted(got_filters.get(field) or []) != sorted(want_filters.get(field, [])):
            diffs.append(f"{field} {got_filters.get(field)} != {want_filters.get(field, [])}")
    for field in ("date_from", "date_to", "answered"):
        if got_filters.get(field) != want_filters.get(field):
            diffs.append(f"{field} {got_filters.get(field)} != {want_filters.get(field)}")
    return diffs


def main() -> int:
    """Run the set and print one line per question, the score and the cost.

    Returns:
        0 when at least 18 of 20 readings are right, 1 otherwise or when the service is down.
    """
    base = os.environ.get("AI_URL", "http://localhost:8003").rstrip("/")
    items = json.loads(SET_PATH.read_text())["questions"]
    right, cost = 0, 0.0
    for number, item in enumerate(items, 1):
        try:
            result = ask(base, item["question"])
        except (urllib.error.URLError, OSError) as error:
            print(f"Can't reach the AI service at {base} ({error}).", file=sys.stderr)
            return 1
        cost += result.get("cost_usd", 0.0)
        diffs = differences(item["expect"], result)
        right += not diffs
        mark = "ok  " if not diffs else "MISS"
        print(f"{number:2d}. {mark} {item['question']}" + (f"  [{'; '.join(diffs)}]" if diffs else ""))
        for note in result.get("notes", []):
            print(f"         note: {note}")
    print(f"\n{right} of {len(items)} read correctly; cost ${cost:.4f}")
    return 0 if right >= 18 else 1


if __name__ == "__main__":
    sys.exit(main())
