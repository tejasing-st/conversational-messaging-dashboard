"""Golden eval set runner (constitution IX; spec 4 FR-327).

Before a prompt or a purpose's model changes, the golden set in services/ai/evals/golden.json is
run on the candidate models. Each case goes through the same prompt builders the features use,
so the eval measures the prompts the marketer actually gets. Grading is plain code:

- question: one reading per question asked (a list of expectations for a message with
  several questions), each with the expected metric and grouping, or refused when out of scope;
- call_summary: the answer has a summary and at least one item in each list (the feature's own
  check);
- judge: the band matches the labelled band (the rule band for that sample call);
- insights: the takeaways pass the feature's figure check (status "ok").

Every call is reserved against the $250 cap and logged with purpose "eval" and the prompt
version it measured, so eval spend shows on the AI spend page. Nothing is saved as a feature
answer.
"""

import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from ai import judge, questions, summaries, takeaways
from ai.budget import Budget
from ai.config import Settings
from ai.feature_call import Feature, FeatureError, call_model
from ai.model_client import ModelClient
from ai.models import EvalCase, EvalReport, EvalRow

GOLDEN_PATH = Path(__file__).resolve().parents[2] / "evals" / "golden.json"
EVAL_FEATURE = Feature("eval", "Model evaluation is off. Add a Claude key to turn it on.")
PURPOSES = ("question", "call_summary", "judge", "insights")


def load_golden(path: Path = GOLDEN_PATH) -> dict[str, Any]:
    """Read the golden set.

    Args:
        path: The golden JSON file.

    Returns:
        Cases by purpose.
    """
    return json.loads(path.read_text(encoding="utf-8"))


def _matches(reading: questions.ModelReading, expect: dict[str, Any]) -> bool:
    """True when one reading matches one expectation."""
    if not expect["supported"]:
        return not reading.supported
    return (reading.supported and reading.metric == expect["metric"]
            and (reading.group_by or "none") == expect["group_by"])


def grade_question(readings: BaseModel | None,
                   expect: dict[str, Any] | list[dict[str, Any]]) -> bool:
    """True when the readings match what was expected, one per question asked.

    Args:
        readings: The model's ModelReadings.
        expect: One expectation, or a list for a message with several questions.

    Returns:
        Whether the number of readings and each reading match.
    """
    if not isinstance(readings, questions.ModelReadings):
        return False
    wanted = expect if isinstance(expect, list) else [expect]
    return (len(readings.questions) == len(wanted)
            and all(_matches(r, e) for r, e in zip(readings.questions, wanted)))


def _expected(expect: dict[str, Any] | list[dict[str, Any]]) -> str:
    """Short text for what a question case expects."""
    wanted = expect if isinstance(expect, list) else [expect]
    return " + ".join(f"{e['metric']} by {e['group_by']}" if e["supported"] else "refused"
                      for e in wanted)


def grade_summary(summary: BaseModel | None) -> bool:
    """True when a summary has text and at least one item in each list."""
    if not isinstance(summary, summaries.ModelSummary):
        return False
    return bool(summary.summary.strip() and summaries._items(summary.went_well)
                and summaries._items(summary.could_be_better))


def grade_judge(verdict: BaseModel | None, band: str) -> bool:
    """True when the judge's band matches the labelled band."""
    return isinstance(verdict, judge.JudgeVerdict) and verdict.band == band


def _describe(parsed: BaseModel | None, stop_reason: str | None) -> str:
    """Short text for what came back."""
    if parsed is None:
        return f"no usable answer ({stop_reason})"
    if isinstance(parsed, questions.ModelReadings):
        return " + ".join("refused" if not r.supported
                          else f"{r.metric} by {r.group_by or 'none'}"
                          for r in parsed.questions) or "no readings"
    if isinstance(parsed, judge.JudgeVerdict):
        return parsed.band
    return "answer"


async def run_evals(*, settings: Settings, budget: Budget, model: ModelClient | None,
                    analytics: Any, ingestion: Any, models: list[str],
                    golden: dict[str, Any] | None = None) -> EvalReport:
    """Run the golden set once per model and grade it.

    Args:
        settings: Service settings (key presence).
        budget: Reservations and the $250 cap.
        model: The model client; None when no key is set.
        analytics: Analytics client (query options and page views).
        ingestion: Ingestion client (call versions, conversations, agents).
        models: Model IDs to compare.
        golden: Cases by purpose; defaults to the shipped golden set.

    Returns:
        Per model and purpose: cases, passes, cost and average time; plus every case.

    Raises:
        FeatureError: 409 when the key is missing or the cap would be passed.
        ServiceUnavailable: When Analytics, Ingestion or Claude can't be reached.
    """
    if not settings.ai_enabled or model is None:
        raise FeatureError(409, EVAL_FEATURE.off_message)
    golden = golden or load_golden()
    options = await analytics.query_options() if golden.get("question") else {}
    agents = await ingestion.agents() if golden.get("call_summary") else []
    cases: list[EvalCase] = []
    totals: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"cases": 0, "passed": 0, "cost": 0.0, "ms": 0.0})

    async def latest_call(call_id: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """The latest version of a call and its conversation."""
        versions = await ingestion.call_versions(call_id)
        call = max(versions, key=lambda v: v["updated_at"])
        return call, await ingestion.conversation(call_id)

    async def ask(model_id: str, purpose: str, case: str, version: str, system: str,
                  prompt: str, output_model: type[BaseModel], max_tokens: int, grade,
                  expected: str) -> None:
        """Send one case, grade it and add it to the totals."""
        started = time.perf_counter()
        outcome = await call_model(settings=settings, budget=budget, model=model,
                                   feature=EVAL_FEATURE, system=system, prompt=prompt,
                                   output_model=output_model, max_tokens=max_tokens,
                                   prompt_version=f"{purpose}:{version}", model_id=model_id)
        passed = bool(grade(outcome.parsed))
        cases.append(EvalCase(model=model_id, purpose=purpose, case=case, passed=passed,
                              note=f"expected {expected}; got "
                                   f"{_describe(outcome.parsed, outcome.stop_reason)}"))
        t = totals[(model_id, purpose)]
        t["cases"] += 1
        t["passed"] += int(passed)
        t["cost"] += outcome.cost_usd
        t["ms"] += (time.perf_counter() - started) * 1000

    for model_id in models:
        for item in golden.get("question", []):
            expect = item["expect"]
            await ask(model_id, "question", item["question"], questions.PROMPT_VERSION,
                      questions.build_system_prompt(options),
                      questions.build_prompt(item["question"]), questions.ModelReadings,
                      questions.MAX_TOKENS, lambda p, e=expect: grade_question(p, e),
                      _expected(expect))
        for call_id in golden.get("call_summary", []):
            call, conversation = await latest_call(call_id)
            await ask(model_id, "call_summary", call_id, summaries.PROMPT_VERSION,
                      summaries.SYSTEM_PROMPT,
                      summaries.build_prompt(call, conversation or {},
                                             summaries._agent_type(call, agents)),
                      summaries.ModelSummary, summaries.MAX_TOKENS, grade_summary,
                      "summary with both lists")
        for item in golden.get("judge", []):
            call, conversation = await latest_call(item["call_id"])
            await ask(model_id, "judge", item["call_id"], judge.PROMPT_VERSION,
                      judge.SYSTEM_PROMPT, judge.build_prompt(call, conversation or {}),
                      judge.JudgeVerdict, judge.MAX_TOKENS,
                      lambda p, b=item["band"]: grade_judge(p, b), item["band"])
        for page in golden.get("insights", []):
            view = await (analytics.metrics_summary("latest") if page == "dashboard"
                          else analytics.metrics_spend("latest"))
            figures = takeaways.flatten(page, view)

            def grade_takeaways(parsed, figs=figures) -> bool:
                """The feature's figure check keeps 3 to 5 takeaways."""
                return (isinstance(parsed, takeaways.ModelTakeaways)
                        and takeaways.check_takeaways(parsed.takeaways, figs).status == "ok")

            await ask(model_id, "insights", page, takeaways.PROMPT_VERSION,
                      takeaways.SYSTEM_PROMPT.format(page=f"{takeaways.PAGE_NAMES[page]} page"),
                      takeaways.build_prompt(figures), takeaways.ModelTakeaways,
                      takeaways.MAX_TOKENS, grade_takeaways, "3-5 takeaways that pass the check")

    rows = [EvalRow(model=m, purpose=p, cases=int(t["cases"]), passed=int(t["passed"]),
                    cost_usd=round(t["cost"], 3),
                    avg_seconds=round(t["ms"] / t["cases"] / 1000, 1) if t["cases"] else None)
            for (m, p), t in totals.items()]
    return EvalReport(rows=rows, cases=cases,
                      total_cost_usd=round(sum(t["cost"] for t in totals.values()), 4))

