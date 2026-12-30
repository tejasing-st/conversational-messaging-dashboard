"""AI spend report: one builder and one markdown renderer (spec 4 F11; research R11).

The page (`GET /ai/spend`), the "Download report" button (`GET /ai/spend/report.md`) and
`make ai-spend` all use these two functions, so they can't disagree. Stored costs are summed at
full precision and each figure is rounded to the cent once (FR-312). No key is needed.
"""

from collections import defaultdict

from ai.config import Settings
from ai.models import PURPOSE_LABELS, BreakdownRow, purpose_label, CostLogEntry, QualityRow, SpendReport
from ai.store import CostRow, Store, now_utc

RECENT = 20


def _cents(value: float) -> float:
    """Round a dollar amount to the cent."""
    return round(value, 2)


def _breakdown(rows: list[CostRow], key_of, label_of, keys: list[str] | None = None,
               ) -> list[BreakdownRow]:
    """Total calls, tokens and cost per key.

    Args:
        rows: Cost-log rows.
        key_of: Function giving a row's key.
        label_of: Function giving a key's plain label.
        keys: Fixed keys to list in order (zeros where unused); None lists the keys present,
            cost descending.

    Returns:
        One BreakdownRow per key.
    """
    totals: dict[str, list[float]] = defaultdict(lambda: [0, 0, 0, 0.0])
    for row in rows:
        t = totals[key_of(row)]
        t[0] += 1
        t[1] += row.input_tokens
        t[2] += row.output_tokens
        t[3] += row.cost_usd
    order = keys if keys is not None else sorted(totals, key=lambda k: (-totals[k][3], k))
    out = []
    for key in order:
        calls, inp, outp, cost = totals[key] if key in totals else (0, 0, 0, 0.0)
        out.append(BreakdownRow(key=key, label=label_of(key), calls=int(calls),
                                input_tokens=int(inp), output_tokens=int(outp),
                                cost_usd=_cents(cost)))
    return out


def _quality(rows: list[CostRow]) -> list[QualityRow]:
    """Unusable answers, average time and prompt versions per purpose.

    Rows logged before the quality columns existed have no stop reason; they count towards a
    purpose's presence but not its figures, so old data never looks like a failure.

    Args:
        rows: Cost-log rows.

    Returns:
        One row per purpose in the log: known purposes in fixed order, then others by name.
    """
    seen = {row.purpose for row in rows}
    order = [p for p in PURPOSE_LABELS if p in seen] + sorted(seen - set(PURPOSE_LABELS))
    out = []
    for purpose in order:
        logged = [r for r in rows if r.purpose == purpose and r.stop_reason is not None]
        times = [r.latency_ms for r in logged if r.latency_ms is not None]
        out.append(QualityRow(
            key=purpose, label=purpose_label(purpose), calls=len(logged),
            unusable=sum(1 for r in logged if r.stop_reason != "end_turn"),
            avg_seconds=round(sum(times) / len(times) / 1000, 1) if times else None,
            prompt_versions=sorted({r.prompt_version for r in logged if r.prompt_version}),
        ))
    return out


def build_report(store: Store, settings: Settings) -> SpendReport:
    """Build the spend report from the cost log and the outside-spend offset.

    Args:
        store: The AI service store (cost log).
        settings: Settings with the offset and the cap.

    Returns:
        The report.
    """
    rows = store.list_costs()
    logged = sum(row.cost_usd for row in rows)
    total = logged + settings.spend_offset_usd
    purposes = list(PURPOSE_LABELS)
    return SpendReport(
        as_of=now_utc(),
        logged_usd=_cents(logged),
        outside_usd=settings.spend_offset_usd,
        total_usd=_cents(total),
        cap_usd=settings.project_cap_usd,
        left_usd=max(0.0, _cents(settings.project_cap_usd - total)),
        by_purpose=_breakdown(rows, lambda r: r.purpose, purpose_label,
                              purposes + sorted({r.purpose for r in rows} - set(purposes))),
        by_model=_breakdown(rows, lambda r: r.model, lambda k: k),
        recent=[CostLogEntry(**row.__dict__) for row in rows[:RECENT]],
        quality=_quality(rows),
    )


def _money(value: float) -> str:
    """Format dollars to the cent, e.g. $1,234.56."""
    return f"${value:,.2f}"


def _table(title: str, first: str, rows: list[BreakdownRow]) -> list[str]:
    """A markdown breakdown table with a heading."""
    lines = [f"## {title}", "", f"| {first} | Calls | Input tokens | Output tokens | Cost |",
             "|---|---:|---:|---:|---:|"]
    lines += [f"| {r.label} | {r.calls:,} | {r.input_tokens:,} | {r.output_tokens:,} | "
              f"{_money(r.cost_usd)} |" for r in rows]
    if not rows:
        lines.append("| No AI calls yet | 0 | 0 | 0 | $0.00 |")
    return lines + [""]


def render_markdown(report: SpendReport) -> str:
    """Render the report as markdown: title, as-of, totals, by purpose, by model.

    Args:
        report: The spend report.

    Returns:
        The markdown text.
    """
    lines = [
        "# AI spend", "", f"As of {report.as_of.replace('T', ' ').replace('Z', ' UTC')}", "",
        "| | Amount |", "|---|---:|",
        f"| Logged by the app | {_money(report.logged_usd)} |",
        f"| Spend outside the app | {_money(report.outside_usd)} |",
        f"| Total | {_money(report.total_usd)} |",
        f"| Cap | {_money(report.cap_usd)} |",
        f"| Left | {_money(report.left_usd)} |", "",
    ]
    lines += _table("By purpose", "Purpose", report.by_purpose)
    lines += _table("By model", "Model", report.by_model)
    lines += _quality_table(report.quality)
    return "\n".join(lines)


def _quality_table(rows: list[QualityRow]) -> list[str]:
    """Markdown table of answer quality by purpose (calls logged with quality data only)."""
    lines = ["## Answer quality by purpose", "",
             "Counts only calls logged with a prompt version and stop reason.", "",
             "| Purpose | Calls | Unusable answers | Average seconds | Prompt versions |",
             "|---|---:|---:|---:|---|"]
    for r in rows:
        seconds = "-" if r.avg_seconds is None else f"{r.avg_seconds:.1f}"
        versions = ", ".join(r.prompt_versions) or "-"
        lines.append(f"| {r.label} | {r.calls:,} | {r.unusable:,} | {seconds} | {versions} |")
    if not rows:
        lines.append("| No AI calls yet | 0 | 0 | - | - |")
    return lines + [""]
