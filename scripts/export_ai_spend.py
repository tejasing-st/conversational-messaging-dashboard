#!/usr/bin/env python3
"""Write the AI spend report to a markdown file (spec 4 F11; research R11).

Fetches `GET /ai/spend/report.md` from the running AI service, the same report the AI spend
page and its "Download report" button use, and writes it to `docs/ai-spend.md` (or `--out`).
Standard library only. Run it with `make ai-spend` while the app is running.

Environment:
    AI_URL: Base URL of the AI service (default http://localhost:8003).
"""

import argparse
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_AI_URL = "http://localhost:8003"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "docs" / "ai-spend.md"
TIMEOUT_SECONDS = 10


def main(argv: list[str] | None = None) -> int:
    """Fetch the markdown report and write it.

    Args:
        argv: Command-line arguments (default: sys.argv[1:]).

    Returns:
        0 on success, 1 when the AI service can't be reached or answers with an error.
    """
    parser = argparse.ArgumentParser(description="Write the AI spend report as markdown.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="Output file (default docs/ai-spend.md)")
    args = parser.parse_args(argv)
    base = os.environ.get("AI_URL", DEFAULT_AI_URL).rstrip("/")
    url = f"{base}/ai/spend/report.md"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            text = response.read().decode("utf-8")
    except (urllib.error.URLError, OSError) as error:
        print(f"Can't reach the AI service at {base} ({error}). "
              "Start the app with ./run.sh and try again.", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
