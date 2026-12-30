"""Sample Analytics views for the takeaway tests (shapes from Analytics' openapi.json)."""


def summary_view(has_data: bool = True) -> dict:
    """A Dashboard MetricsSummary."""
    return {
        "version_mode": "latest", "has_data": has_data, "total_calls": 1234,
        "answer_rate": {"value": 0.8123, "numerator": 1002, "denominator": 1234, "note": None},
        "booking_rate": {"value": 0.4112, "numerator": 412, "denominator": 1002, "note": None},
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


def _rate(value, calls=200, label="answered calls"):
    """A rate Figure with confidence."""
    return {"value": value, "numerator": None, "denominator": calls, "denominator_label": label,
            "note": None, "confidence": {"level": "High", "reason": "High", "calls": calls,
                                         "missing_outcome": 0}}


def _agent_stats(answered, booking):
    """Rates shared by agent groups and agent rows."""
    return {"answered": answered, "booking_rate": _rate(booking, answered),
            "lead_rate": _rate(0.6, answered), "non_lead_share": _rate(0.4, answered),
            "good_share": _rate(0.36, answered), "ok_share": _rate(0.45, answered),
            "poor_share": _rate(0.19, answered), "no_conversation_share": _rate(None, answered)}


def agents_view(has_data: bool = True) -> dict:
    """An Agents page view: two groups and two agent rows."""
    return {
        "version_mode": "latest", "has_data": has_data, "empty_message": None,
        "agents_file_loaded": True, "note": None, "caption": "Rates are out of answered calls.",
        "groups": [{"label": "Human agents", "agents": 22, **_agent_stats(3287, 0.3051)},
                   {"label": "AI agents", "agents": 10, **_agent_stats(658, 0.3055)}],
        "rows": [{"agent_id": "agt_25", "label": "AI Assistant 1", "type_label": "AI",
                  "locations": ["Bayside Office"], **_agent_stats(183, 0.2951)},
                 {"agent_id": "agt_01", "label": "Logan Pierce", "type_label": "Human",
                  "locations": ["Downtown"], **_agent_stats(150, 0.41)}],
        "caller_number_hash": "SHOULD-NOT-APPEAR",
    }


def paths_view(has_data: bool = True, agent_type: str = "all") -> dict:
    """A Paths page view: overall rate, two paths (one grouped) and one step."""
    return {
        "version_mode": "latest", "agent_type": agent_type, "has_data": has_data,
        "empty_message": None, "conversations_loaded": True, "min_calls": 30,
        "caption": "Booking rate = booked ÷ answered calls.",
        "overall_booking_rate": _rate(0.3052, 3945),
        "paths": [
            {"kind": "path", "label": "Greeting → Qualify → Offer booking",
             "steps": ["Greeting", "Qualify", "Offer booking"], "answered": 430, "bookings": 430,
             "booking_rate": _rate(1.0, 430), "difference_points": 69.5},
            {"kind": "other_paths", "label": "Other paths", "steps": [], "answered": 585,
             "bookings": 0, "booking_rate": _rate(0.0, 585), "difference_points": -30.5}],
        "steps": [{"step": "Offer booking", "with_step": _rate(0.6924, 1739),
                   "without_step": _rate(0.0, 2206)}],
    }


def scoring_view(has_data: bool = True) -> dict:
    """A Scoring page view: band summaries and a judge section with a disagreement."""
    def summary(label, answered, not_answered=None):
        return {"label": label, "answered": answered, "good": _rate(0.3612, answered),
                "ok": _rate(0.4525, answered), "poor": _rate(0.1863, answered),
                "no_conversation": _rate(0.0, answered), "not_answered": not_answered}
    return {
        "version_mode": "latest", "has_data": has_data, "empty_message": None,
        "conversations_loaded": True, "rules_text": "Good: ...", "caption": "Shares ...",
        "summaries": [summary("All agents", 3945, 1055), summary("AI agents", 658)],
        "judge": {"available": True, "message": None, "has_run": True, "sample_size": 100,
                  "scored": 100, "failed": 0,
                  "agreement": _rate(0.65, 100, "calls the judge scored"),
                  "disagreements": [{"call_id": "c_000330", "rule_band": "Good",
                                     "judge_band": "OK", "reason": "TRANSCRIPT-TEXT"}],
                  "failures": [], "note": "The AI judge uses the latest version of each call."},
    }
