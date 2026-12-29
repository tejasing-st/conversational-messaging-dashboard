"""Sample Analytics views for the takeaway tests (shapes from Analytics' openapi.json)."""


def summary_view(has_data: bool = True) -> dict:
    """A Dashboard MetricsSummary."""
    return {
        "version_mode": "latest", "has_data": has_data, "total_calls": 1234,
        "answer_rate": {"value": 0.8123, "numerator": 1002, "denominator": 1234, "note": None},
        "outcome_breakdown": [
            {"label": "Booked", "count": 412, "share": 0.3339, "denominator": 1234},
            {"label": "Not qualified", "count": 200, "share": 0.1621, "denominator": 1234}],
        "total_revenue": 123456.78,
        "revenue_per_call": {"value": 100.0461, "numerator": 123456.78, "denominator": 1234},
        "average_booking_value": {"value": None, "numerator": None, "denominator": 0,
                                  "note": "No booked calls yet"},
        "calls_by_day": [{"date": "2026-10-10", "count": 600}],
        "average_duration_seconds": {"value": 314.4, "numerator": 388000, "denominator": 1234},
        "calls_by_campaign": [{"label": "Social Ads", "count": 300, "share": 0.2431,
                               "denominator": 1234}],
        "caller_number_hash": "SHOULD-NOT-APPEAR",
    }


def _fig(value, label="calls"):
    """A spend Figure."""
    return {"value": value, "numerator": None, "denominator": None, "denominator_label": label,
            "note": None if value is not None else "No leads yet", "confidence": None}


def _row(label, spend, cpl, ros):
    """One spend row."""
    return {"label": label, "kind": "paid", "spend": spend, "spend_note": None, "calls": 40,
            "leads": 10, "bookings": 5, "booked_revenue": 1700.0, "non_leads": 8,
            "cost_per_call": _fig(spend / 40), "cost_per_lead": _fig(cpl),
            "cost_per_booking": _fig(spend / 5), "return_on_spend": _fig(ros),
            "non_lead_share": _fig(0.2), "spend_on_non_leads": _fig(spend * 0.2),
            "above_average_non_leads": False}


def spend_view(has_data: bool = True) -> dict:
    """A Spend page SpendView."""
    return {
        "version_mode": "latest", "has_data": has_data, "empty_message": None,
        "period": {"start": "2026-10-10", "end": "2026-10-12", "days": 3},
        "totals": {"spend": 510.0, "spend_note": None, "calls": 120, "leads": 30, "bookings": 15,
                   "booked_revenue": 5100.0, "non_leads": 24, "cost_per_call": _fig(4.25),
                   "cost_per_lead": _fig(17.0), "cost_per_booking": _fig(34.0),
                   "return_on_spend": _fig(10.0), "non_lead_share": _fig(0.2),
                   "spend_on_non_leads": _fig(102.0), "all_calls_non_lead_share": _fig(0.2),
                   "caption": "x"},
        "campaigns": [_row("Social Ads", 300.0, 30.0, 5.6667), _row("Paid Search", 210.0, None,
                                                                    8.0952)],
        "channels": [_row("Social", 300.0, 30.0, 5.6667)],
        "locations": [],
        "chart": [], "location_caption": "x",
    }
