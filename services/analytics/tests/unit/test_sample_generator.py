"""Tests for the sample conversation generator (spec 3 task T016; research R11).

The script lives outside the service, so it is imported by file path.
"""

import csv
import importlib.util
from collections import Counter
from pathlib import Path

import pytest

from analytics.scoring import BAND_GOOD, BAND_OK, BAND_POOR, STEP_NAMES, rule_band

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "scripts" / "generate_conversations.py"
CALLS = ROOT / "sample-data" / "calls.csv"


@pytest.fixture(scope="module")
def generator():
    """Load scripts/generate_conversations.py as a module."""
    spec = importlib.util.spec_from_file_location("generate_conversations", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def latest_answered() -> dict[str, dict]:
    """Latest version of each sample call that was answered, by call_id."""
    latest: dict[str, dict] = {}
    with CALLS.open(newline="") as fh:
        for row in csv.DictReader(fh):
            current = latest.get(row["call_id"])
            if current is None or row["updated_at"] > current["updated_at"]:
                latest[row["call_id"]] = row
    return {cid: row for cid, row in latest.items() if row["answered"] == "true"}


@pytest.fixture(scope="module")
def rows(generator) -> list[dict]:
    """Rows built from the sample calls."""
    return generator.build_rows(CALLS)


def test_same_output_on_two_runs(generator, rows) -> None:
    """The generator is deterministic."""
    assert generator.build_rows(CALLS) == rows


def test_one_row_per_answered_call(rows, latest_answered) -> None:
    """Exactly one row for each answered sample call."""
    ids = [r["call_id"] for r in rows]
    assert len(ids) == len(set(ids))
    assert set(ids) == set(latest_answered)


def test_only_allowed_steps(rows) -> None:
    """Every step is one of the eight allowed steps."""
    for row in rows:
        steps = row["steps"].split("|")
        assert steps and all(step in STEP_NAMES for step in steps)
        assert row["objection_raised"] in {"true", "false"}
        assert row["transcript"]


def test_booked_calls_offer_booking(rows, latest_answered) -> None:
    """A booked call always includes offer_booking."""
    for row in rows:
        if latest_answered[row["call_id"]]["outcome"] == "booked":
            assert "offer_booking" in row["steps"].split("|")


def test_all_three_bands_occur(rows, latest_answered) -> None:
    """Good, OK and Poor all occur in the sample."""
    bands = Counter()
    for row in rows:
        call = latest_answered[row["call_id"]]
        conversation = {"steps": row["steps"].split("|"),
                        "objection_raised": row["objection_raised"] == "true"}
        bands[rule_band({"answered": True, "outcome": call["outcome"] or None}, conversation)] += 1
    assert bands[BAND_GOOD] > 0 and bands[BAND_OK] > 0 and bands[BAND_POOR] > 0


def test_about_forty_percent_objections(rows) -> None:
    """About 40% of conversations have objection_raised true."""
    share = sum(r["objection_raised"] == "true" for r in rows) / len(rows)
    assert 0.35 <= share <= 0.45
