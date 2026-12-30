"""Flattening page views into named figures (spec 4 task T042; research R9)."""

from takeaway_views import agents_view, paths_view, scoring_view, spend_view, summary_view

from ai.takeaways import display, display_forms, flatten


def _by_id(figures):
    """Figures keyed by ID."""
    return {f.id: f for f in figures}


def test_summary_figures_have_stable_ids_and_kinds() -> None:
    """The Dashboard view becomes named figures with the right kinds."""
    figs = _by_id(flatten("dashboard", summary_view()))
    assert (figs["total_calls"].kind, figs["total_calls"].value) == ("count", 1234)
    assert figs["answer_rate"].kind == "percent" and figs["answer_rate"].value == 0.8123
    assert (figs["booking_rate"].kind, figs["booking_rate"].value) == ("percent", 0.4112)
    assert figs["booking_rate"].label == "Booking rate (of answered calls)"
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


def test_agents_figures_cover_groups_and_each_agent() -> None:
    """Human and AI groups plus every agent row become named figures; nulls are left out."""
    figs = _by_id(flatten("agents", agents_view()))
    assert figs["group.human_agents.booking_rate"].kind == "percent"
    assert figs["group.ai_agents.answered"].value == 658
    assert figs["group.ai_agents.agents"].value == 10
    assert figs["agent.ai_assistant_1.booking_rate"].label == "AI Assistant 1 (AI agent): booking rate"
    assert figs["agent.logan_pierce.lead_rate"].value == 0.6
    assert "group.human_agents.no_conversation_share" not in figs


def test_paths_figures_cover_overall_paths_and_steps() -> None:
    """Overall rate, each path (with its point difference) and each step's with/without rates."""
    figs = _by_id(flatten("paths", paths_view()))
    assert figs["overall.booking_rate"].value == 0.3052
    assert figs["path.1.booking_rate"].label == "Path Greeting → Qualify → Offer booking: booking rate"
    assert (figs["path.1.difference"].kind, figs["path.1.difference"].value) == ("points", 69.5)
    assert figs["path.2.answered"].label == "Other paths: answered calls"
    assert figs["step.offer_booking.with"].value == 0.6924
    assert figs["step.offer_booking.without"].kind == "percent"


def test_scoring_figures_cover_bands_and_judge_without_text() -> None:
    """Band shares per group and judge counts; no transcript-derived text is sent."""
    items = flatten("scoring", scoring_view())
    figs = _by_id(items)
    assert figs["band.all_agents.good"].value == 0.3612
    assert figs["band.all_agents.not_answered"].value == 1055
    assert "band.ai_agents.not_answered" not in figs
    assert figs["judge.agreement"].value == 0.65
    assert figs["judge.scored"].value == 100
    assert "TRANSCRIPT-TEXT" not in repr(items) and "c_000330" not in repr(items)


def test_point_differences_display_with_sign() -> None:
    """Point differences show as +69.5 pts / −30.5 pts and accept the bare number too."""
    figs = _by_id(flatten("paths", paths_view()))
    up, down = figs["path.1.difference"], figs["path.2.difference"]
    assert display(up) == "+69.5 pts" and display(down) == "-30.5 pts"
    assert {"+69.5pts", "69.5", "69.5pts"} <= display_forms(up)
    assert {"-30.5pts", "30.5"} <= display_forms(down)
