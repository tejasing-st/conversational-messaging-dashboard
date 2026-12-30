#!/usr/bin/env python3
"""Run the golden eval set on one or more models and write the results (constitution IX).

Posts to `POST /ai/evals` on the running AI service, which holds the Claude key, sends every
golden case (services/ai/evals/golden.json) through the features' own prompts once per model,
logs each call as purpose "eval" inside the $250 cap, and grades the answers. The results are
written to `docs/evals.md` (or `--out`).

This spends real money (a run of two models costs well under $1), so it refuses to run without
`--yes-spend`. Standard library only.

Usage:
    python3 scripts/run_evals.py --yes-spend --models claude-haiku-5-5,claude-sonnet-5-6

Environment:
    AI_URL: Base URL of the AI service (default http://localhost:8003).
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_AI_URL = "http://localhost:8003"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "docs" / "evals.md"
DEFAULT_MODELS = "claude-haiku-5-5,claude-sonnet-5-6"
TIMEOUT_SECONDS = 600


def render(report: dict) -> str:
    """The eval report as markdown: a summary table, then every case.

    Args:
        report: The EvalReport JSON.

    Returns:
        Markdown text.
    """
    lines = ["# Model evaluation (golden set)", "",
             "Written by `scripts/run_evals.py`. Cases: `services/ai/evals/golden.json`.", "",
             f"Total cost of this run: ${report['total_cost_usd']:.4f}", "",
             "| Model | Purpose | Passed | Cost | Average seconds |", "|---|---|---:|---:|---:|"]
    for r in report["rows"]:
        seconds = "-" if r["avg_seconds"] is None else f"{r['avg_seconds']:.1f}"
        lines.append(f"| {r['model']} | {r['purpose']} | {r['passed']}/{r['cases']} |"
                     f" ${r['cost_usd']:.3f} | {seconds} |")
    lines += ["", "## Cases", "", "| Model | Purpose | Case | Result | Note |",
              "|---|---|---|---|---|"]
    for c in report["cases"]:
        result = "pass" if c["passed"] else "fail"
        lines.append(f"| {c['model']} | {c['purpose']} | {c['case'].replace('|', '/')} |"
                     f" {result} | {c['note']} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Run the evals and write the markdown file.

    Args:
        argv: Command-line arguments (default: sys.argv[1:]).

    Returns:
        0 on success; 1 when the service can't be reached or refuses; 2 without --yes-spend.
    """
    parser = argparse.ArgumentParser(description="Run the golden eval set (paid).")
    parser.add_argument("--models", default=DEFAULT_MODELS,
                        help=f"Comma-separated model IDs (default {DEFAULT_MODELS})")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="Output file (default docs/evals.md)")
    parser.add_argument("--yes-spend", action="store_true",
                        help="Confirm this run may spend money on Claude calls")
    args = parser.parse_args(argv)
    if not args.yes_spend:
        print("This run calls Claude and costs money. Add --yes-spend to run it.",
              file=sys.stderr)
        return 2
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    base = os.environ.get("AI_URL", DEFAULT_AI_URL).rstrip("/")
    request = urllib.request.Request(f"{base}/ai/evals", method="POST",
                                     data=json.dumps({"models": models}).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            report = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        print(f"The AI service refused the run ({error.code}): "
              f"{error.read().decode('utf-8', 'replace')}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"Could not reach the AI service at {base}: {error}", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(report), encoding="utf-8")
    print(f"Wrote {args.out} (cost ${report['total_cost_usd']:.4f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
