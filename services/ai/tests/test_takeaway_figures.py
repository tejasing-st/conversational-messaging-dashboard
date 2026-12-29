"""Flattening page views into named figures (spec 4 task T042; research R9)."""

from takeaway_views import spend_view, summary_view

from ai.takeaways import flatten


def _by_id(figures):
    """Figures keyed by ID."""
    return {f.id: f for f in figures}


def test_summary_figures_have_stable_ids_and_kinds() -> None:
    """The Dashboard view becomes named figures with the right kinds."""
    figs = _by_id(flatten("dashboard", summary_view()))
    assert (figs["total_calls"].kind, figs["total_calls"].value) == ("count", 1234)
    assert figs["answer_rate"].kind == "percent" and figs["answer_rate"].value == 0.8123
    assert figs["total_revenue"].kind == "money"
    assert figs["average_duration"].kind == "seconds"
    assert figs["outcome.booked.count"].label == "Booked calls"
    assert figs["outcome.booked.share"].kind == "percent"
    assert figs["campaign.social_ads.count"].value == 300
    assert flatten("dashboard", summary_view()) == flatten("dashboard", summary_view())


def test_spend_figures_have_stable_ids_and_kinds() -> None:
    """The Spend view becomes totals and per-row figures."""
    figs = _by_id(flatten("spend", spend_view()))
    assert (figs["totals.spend"].kind, figs["totals.spend"].value) == ("money", 510.0)
    assert figs["totals.return_on_spend"].kind == "ratio"
    assert figs["totals.non_lead_share"].kind == "percent"
    assert figs["campaign.social_ads.cost_per_lead"].value == 30.0
    assert figs["channel.social.spend"].label == "Social (channel): spend"
    assert figs["period.days"].value == 3


def test_null_figures_are_left_out() -> None:
    """Dashes (null values) aren't sent."""
    dash = _by_id(flatten("dashboard", summary_view()))
    spend = _by_id(flatten("spend", spend_view()))
    assert "average_booking_value" not in dash
    assert "campaign.paid_search.cost_per_lead" not in spend


def test_no_call_level_field_appears() -> None:
    """Only page figures are flattened; unknown fields such as a caller hash never appear."""
    text = repr(flatten("dashboard", summary_view())) + repr(flatten("spend", spend_view()))
    assert "SHOULD-NOT-APPEAR" not in text and "caller" not in text.lower()
