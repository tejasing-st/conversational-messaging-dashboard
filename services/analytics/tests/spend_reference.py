"""Independent reference calculation of the Spend page over sample-data/*.csv (spec 2 SC-102).

Deliberately plain code that reads the CSV files with the csv module and imports nothing from
the analytics package, so its numbers can check the spend calculations. It follows the spec
text (FR-102 to FR-117) directly rather than the implementation's structure.
"""

import csv
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SAMPLE = Path(__file__).resolve().parents[3] / "sample-data"
CHANNEL_NAMES = {
    "paid_search": "Paid search", "social": "Social", "display": "Display",
    "organic": "Organic", "direct": "Direct", "referral": "Referral",
}


def read(name: str) -> list[dict[str, str]]:
    """Read one sample CSV file.

    Args:
        name: File name in sample-data/.

    Returns:
        Rows keyed by column name.
    """
    with open(SAMPLE / name, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _utc(text: str) -> datetime:
    """Parse ISO 8601 text as a UTC datetime.

    Args:
        text: Timestamp text.

    Returns:
        The aware UTC datetime.
    """
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def pick_calls(raw_calls: list[dict[str, str]], mode: str) -> list[dict[str, str]]:
    """Return the call set for a version mode.

    Args:
        raw_calls: Every row of calls.csv.
        mode: "latest" (newest updated_at per call_id) or "all".

    Returns:
        The rows counted in that mode.
    """
    if mode == "all":
        return list(raw_calls)
    newest: dict[str, dict[str, str]] = {}
    for row in raw_calls:
        kept = newest.get(row["call_id"])
        if kept is None or _utc(row["updated_at"]) > _utc(kept["updated_at"]):
            newest[row["call_id"]] = row
    return list(newest.values())


def _tally(rows: list[dict[str, str]]) -> dict[str, float]:
    """Count calls, leads, bookings, booked revenue and non-leads.

    Args:
        rows: Calls in one group.

    Returns:
        The counts.
    """
    return {
        "calls": len(rows),
        "leads": sum(1 for r in rows if r["outcome"] in ("booked", "qualified_lead")),
        "bookings": sum(1 for r in rows if r["outcome"] == "booked"),
        "booked_revenue": sum(float(r["revenue_usd"] or 0) for r in rows
                              if r["outcome"] == "booked"),
        "non_leads": sum(1 for r in rows if r["outcome"] == "not_qualified"),
    }


def reference(mode: str = "latest") -> dict:
    """Compute every Spend page number for the sample data.

    Args:
        mode: "latest" or "all".

    Returns:
        period_days, total_spend, all_calls / all_non_leads, and per-table dictionaries
        keyed by row label, each holding spend, the counts and spend_on_non_leads, plus totals.
    """
    calls = pick_calls(read("calls.csv"), mode)
    campaigns = {c["campaign_id"]: c for c in read("campaigns.csv")}
    location_names = {loc["location_id"]: loc["name"] for loc in read("locations.csv")}

    # Each call counts on its local start date (its location's timezone; UTC when unknown).
    zones = {loc["location_id"]: ZoneInfo(loc["timezone"]) for loc in read("locations.csv")}
    dates = [_utc(r["started_at"]).astimezone(zones.get(r["location_id"], timezone.utc)).date()
             for r in calls]
    days = (max(dates) - min(dates)).days + 1
    spend = {cid: float(c["daily_budget_usd"]) * days for cid, c in campaigns.items()}

    def with_spend(rows: list[dict[str, str]], amount: float | None) -> dict:
        """Counts for a group plus its spend and spend on non-leads."""
        counts = _tally(rows)
        share = counts["non_leads"] / counts["calls"] if counts["calls"] else None
        counts["spend"] = amount
        counts["spend_on_non_leads"] = (amount * share
                                        if amount and share is not None else None)
        return counts

    # Campaign table.
    campaign_rows: dict[str, dict] = {}
    for cid, camp in campaigns.items():
        rows = [r for r in calls if r["campaign_id"] == cid]
        if rows or spend[cid] > 0:
            campaign_rows[camp["name"]] = with_spend(rows, spend[cid])
    no_campaign = [r for r in calls if not r["campaign_id"]]
    unknown = [r for r in calls if r["campaign_id"] and r["campaign_id"] not in campaigns]
    if no_campaign:
        campaign_rows["No campaign"] = with_spend(no_campaign, None)
    if unknown:
        campaign_rows["Unknown campaign"] = with_spend(unknown, None)

    # Totals: paid campaigns (budget > 0) only.
    paid_ids = [cid for cid in campaigns if spend[cid] > 0]
    paid_calls = [r for r in calls if r["campaign_id"] in paid_ids]
    totals = _tally(paid_calls)
    totals["spend"] = sum(spend[cid] for cid in paid_ids)
    totals["spend_on_non_leads"] = sum(
        campaign_rows[campaigns[cid]["name"]]["spend_on_non_leads"] or 0 for cid in paid_ids)

    # Channel table: calls by their own channel, spend by campaign channel.
    channel_rows: dict[str, dict] = {}
    channels = {r["marketing_channel"] for r in calls} | {
        campaigns[cid]["channel"] for cid in paid_ids}
    for channel in channels:
        rows = [r for r in calls if r["marketing_channel"] == channel]
        amount = sum(spend[cid] for cid, c in campaigns.items() if c["channel"] == channel)
        channel_rows[CHANNEL_NAMES[channel]] = with_spend(rows, amount)

    # Location table: each paid campaign's spend split by its share of calls per location.
    location_rows: dict[str, dict] = {}
    labels = {r["location_id"]: location_names.get(r["location_id"], "Unknown location")
              for r in calls}
    for label in set(labels.values()):
        rows = [r for r in calls if labels[r["location_id"]] == label]
        amount = 0.0
        for cid in paid_ids:
            campaign_calls = [r for r in calls if r["campaign_id"] == cid]
            if campaign_calls:
                here = sum(1 for r in campaign_calls if labels[r["location_id"]] == label)
                amount += spend[cid] * here / len(campaign_calls)
        location_rows[label] = with_spend(rows, amount)

    return {
        "period_days": days,
        "period_start": min(dates).isoformat(),
        "period_end": max(dates).isoformat(),
        "total_spend": totals["spend"],
        "all_calls": len(calls),
        "all_non_leads": sum(1 for r in calls if r["outcome"] == "not_qualified"),
        "campaigns": campaign_rows,
        "channels": channel_rows,
        "locations": location_rows,
        "totals": totals,
    }
