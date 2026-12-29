"""AI spend report: one builder and one markdown renderer (spec 4 F11; research R11).

The page (`GET /ai/spend`), the "Download report" button (`GET /ai/spend/report.md`) and
`make ai-spend` all use these two functions, so they can't disagree. Stored costs are summed at
full precision and each figure is rounded to the cent once (FR-312). No key is needed.
"""

from collections import defaultdict

from ai.config import Settings
from ai.models import PURPOSE_LABELS, BreakdownRow, CostLogEntry, SpendReport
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
        by_purpose=_breakdown(rows, lambda r: r.purpose, lambda k: PURPOSE_LABELS.get(k, k),
                              purposes + sorted({r.purpose for r in rows} - set(purposes))),
        by_model=_breakdown(rows, lambda r: r.model, lambda k: k),
        recent=[CostLogEntry(**row.__dict__) for row in rows[:RECENT]],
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
    return "\n".join(lines)
