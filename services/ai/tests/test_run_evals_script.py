"""scripts/run_evals.py: refuses without --yes-spend and renders the report (constitution IX)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "run_evals.py"
REPORT = {
    "total_cost_usd": 0.1234,
    "rows": [{"model": "claude-haiku-5-5", "purpose": "question", "cases": 2, "passed": 1,
              "cost_usd": 0.001, "avg_seconds": 1.5}],
    "cases": [{"model": "claude-haiku-5-5", "purpose": "question", "case": "A | B?",
               "passed": False, "note": "expected refused; got calls by none"}],
}


def _load():
    """Import the script by file path."""
    spec = importlib.util.spec_from_file_location("run_evals", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_refuses_without_yes_spend(tmp_path, capsys) -> None:
    """No --yes-spend: exit 2, nothing written, nothing sent."""
    out = tmp_path / "evals.md"
    assert _load().main(["--out", str(out)]) == 2
    assert not out.exists()
    assert "--yes-spend" in capsys.readouterr().err


def test_render_lists_rows_and_cases() -> None:
    """The markdown has the summary row, the case (pipes escaped) and the total cost."""
    text = _load().render(REPORT)
    assert "| claude-haiku-5-5 | question | 1/2 | $0.001 | 1.5 |" in text
    assert "A / B?" in text and "fail" in text
    assert "$0.1234" in text
