#!/usr/bin/env python3
"""Live endpoint checks for /test-api ... live.

Checks the running services against the sample-data figures in the spec quickstarts. It makes no
paid AI call: only GET endpoints and Analytics' POST /query, which runs no AI. Standard library
only.

Usage:
    python3 .claude/skills/test-api/live_check.py [ingestion|analytics|gateway|ai]

Environment (defaults match run.sh):
    INGESTION_URL, ANALYTICS_URL, GATEWAY_URL, AI_URL

Exit code 0 when every check passes, 1 otherwise.
"""

import json
import os
import sys
import urllib.error
import urllib.request

URLS = {
    "ingestion": os.environ.get("INGESTION_URL", "http://localhost:8001"),
    "analytics": os.environ.get("ANALYTICS_URL", "http://localhost:8002"),
    "gateway": os.environ.get("GATEWAY_URL", "http://localhost:8000"),
    "ai": os.environ.get("AI_URL", "http://localhost:8003"),
}
ORDER = ("ingestion", "analytics", "gateway", "ai")
RESULTS: list[bool] = []


def fetch(url: str, body: dict | None = None) -> tuple[int, object, str]:
    """GET (or POST JSON when body is given) and return status, decoded JSON and raw text."""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read().decode()
            return response.status, json.loads(raw), raw
    except urllib.error.HTTPError as error:
        raw = error.read().decode()
        return error.code, json.loads(raw or "{}"), raw


def check(name: str, ok: bool, observed: object) -> None:
    """Print one PASS/FAIL line and record the result."""
    RESULTS.append(bool(ok))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}  (observed: {observed})")


def value(figure: dict | None) -> float | None:
    """The number inside a figure object such as {"value": ..., "numerator": ...}."""
    return (figure or {}).get("value")


def ingestion(base: str) -> None:
    """Row counts of the five sample files and the data state."""
    for path, expected in (("/locations", 8), ("/campaigns", 12), ("/call-versions", 5411),
                           ("/agents", 32), ("/conversations", 3945)):
        _, rows, _ = fetch(base + path)
        check(f"{path} has {expected} rows", len(rows) == expected, len(rows))
    _, state, _ = fetch(base + "/data-state")
    check("/data-state has an upload id", state.get("upload_id") is not None, state)


def analytics(base: str) -> None:
    """Summary, spend, agents and the query engine against quickstart figures."""
    for mode, expected in (("latest", 5000), ("all", 5411)):
        _, summary, _ = fetch(f"{base}/metrics/summary?version_mode={mode}")
        check(f"summary total calls ({mode}) = {expected}", summary.get("total_calls") == expected,
              summary.get("total_calls"))
        if mode == "latest":
            rate = summary.get("booking_rate") or {}
            check("summary booking rate = 30.5% (1,204 of 3,945 answered calls)",
                  (rate.get("numerator"), rate.get("denominator")) == (1204, 3945)
                  and rate.get("denominator_label") == "answered calls",
                  (rate.get("numerator"), rate.get("denominator"), rate.get("denominator_label")))
    _, spend, _ = fetch(f"{base}/metrics/spend?version_mode=latest")
    totals = spend.get("totals", {})
    check("spend total = $85,800.00", totals.get("spend") == 85800.0, totals.get("spend"))
    non_leads = value(totals.get("spend_on_non_leads"))
    check("spend on non-leads = $29,938.22", non_leads is not None and round(non_leads, 2) == 29938.22,
          non_leads)
    _, agents, _ = fetch(f"{base}/metrics/agents?version_mode=latest")
    groups = {g.get("label"): g.get("answered") for g in agents.get("groups", [])}
    check("agent groups: human 3,287 and AI 658 answered",
          groups.get("Human agents") == 3287 and groups.get("AI agents") == 658, groups)
    _, options, _ = fetch(f"{base}/query/options")
    check("query options: 19 metrics", len(options.get("metrics", [])) == 19,
          len(options.get("metrics", [])))
    groups = options.get("question_groups", [])
    check("query options: 6 quick questions, 7 topics with 42 questions",
          len(options.get("quick_questions", [])) == 6 and len(groups) == 7
          and sum(len(g.get("questions", [])) for g in groups) == 42,
          (len(options.get("quick_questions", [])), len(groups),
           sum(len(g.get("questions", [])) for g in groups)))
    status, answer, _ = fetch(f"{base}/query", {"metric": "booking_rate", "group_by": "channel",
                                                 "filters": {}, "version_mode": "latest"})
    top = (answer.get("rows") or [{}])[0]
    check("query booking rate by channel: 6 rows, Direct first at 41.2%",
          status == 200 and len(answer.get("rows", [])) == 6 and top.get("key") == "direct"
          and round(value(top.get("value")) or 0, 3) == 0.412,
          (status, len(answer.get("rows", [])), top.get("key")))


def gateway(base: str) -> None:
    """Health of every service, a summary and a call history through the gateway."""
    _, health, _ = fetch(base + "/api/health")
    services = health.get("services", {})
    check("/api/health: every service ok", services and all(v == "ok" for v in services.values()),
          services)
    _, summary, _ = fetch(base + "/api/metrics/summary?version_mode=latest")
    check("summary through gateway = 5,000", summary.get("total_calls") == 5000,
          summary.get("total_calls"))
    _, history, _ = fetch(base + "/api/calls/c_000113/history")
    times = [v.get("updated_at") for v in history.get("versions", [])]
    check("c_000113 has 2 versions in update-time order", len(times) == 2 and times == sorted(times),
          times)
    agents = {v.get("fields", {}).get("Agent") for v in history.get("versions", [])}
    check("c_000113 Agent shows the name Rowan Price, not agt_12", agents == {"Rowan Price"}, agents)


def ai(base: str) -> None:
    """Status, spend report and cost log; no paid call."""
    _, status, raw_status = fetch(base + "/ai/status")
    check("status has ai_enabled, model, total_spend_usd",
          all(k in status for k in ("ai_enabled", "model", "total_spend_usd")),
          {k: status.get(k) for k in ("ai_enabled", "model", "total_spend_usd")})
    _, log, raw_log = fetch(base + "/ai/cost-log")
    fields = ("model", "purpose", "input_tokens", "output_tokens", "cost_usd")
    check("every cost-log row has model, purpose, tokens and cost",
          all(all(f in row for f in fields) for row in log), f"{len(log)} rows")
    labels = {row.get("purpose_label") for row in log}
    check("every cost-log row has a plain purpose_label",
          None not in labels and labels <= {"AI judge", "Transcript rewrite", "Questions",
                                            "AI takeaways", "Call summaries"}, sorted(map(str, labels)))
    _, spend, raw_spend = fetch(base + "/ai/spend")
    logged = round(sum(row["cost_usd"] for row in log), 2)
    check("spend total = logged + outside; logged = cost-log sum to the cent",
          spend.get("logged_usd") == logged
          and round(spend.get("logged_usd", 0) + spend.get("outside_usd", 0), 2) == spend.get("total_usd"),
          (spend.get("logged_usd"), logged, spend.get("total_usd")))
    check("no key in responses", all("sk-ant" not in raw for raw in (raw_status, raw_log, raw_spend)),
          "scanned status, cost log, spend")


def main() -> int:
    """Run the checks for one service or all four."""
    wanted = sys.argv[1:] or list(ORDER)
    unknown = [w for w in wanted if w not in ORDER]
    if unknown:
        print(f"Unknown service {unknown}; use one of {', '.join(ORDER)}.", file=sys.stderr)
        return 1
    for name in ORDER:
        if name not in wanted:
            continue
        base = URLS[name].rstrip("/")
        print(f"== {name} ({base})")
        try:
            fetch(base + ("/api/health" if name == "gateway" else "/health"))
        except (urllib.error.URLError, OSError) as error:
            print(f"  SKIP  {name} is not running ({error}). Start the app with ./run.sh.")
            RESULTS.append(False)
            continue
        globals()[name](base)
    passed = sum(RESULTS)
    print(f"\n{passed} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
