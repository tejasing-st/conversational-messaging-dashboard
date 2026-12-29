"""Saved readings, takeaways and call summaries (spec 4 task T006; data-model.md)."""

from ai.store import Store, question_key


def test_question_key_normalises_text() -> None:
    """Case, inner whitespace and edges do not change the key."""
    assert question_key("  Which CHANNEL\n had   the best rate? ") == "which channel had the best rate?"


def test_saved_reading_round_trip_and_replace(tmp_path) -> None:
    """A reading is found only for the same key, version mode and data state; saving replaces."""
    store = Store(tmp_path / "ai.db")
    store.save_reading("which channel", "latest", 7, {"status": "answered", "n": 1})
    assert store.get_reading("which channel", "latest", 7) == {"status": "answered", "n": 1}
    assert store.get_reading("which channel", "all", 7) is None
    assert store.get_reading("which channel", "latest", 8) is None
    store.save_reading("which channel", "latest", 7, {"status": "answered", "n": 2})
    assert store.get_reading("which channel", "latest", 7) == {"status": "answered", "n": 2}


def test_null_data_state_is_zero(tmp_path) -> None:
    """A null upload ID is stored as data state 0."""
    store = Store(tmp_path / "ai.db")
    store.save_reading("q", "latest", None, {"x": 1})
    assert store.get_reading("q", "latest", 0) == {"x": 1}


def test_saved_takeaways_keyed_by_page_mode_state(tmp_path) -> None:
    """Takeaways are kept per page, version mode and data state."""
    store = Store(tmp_path / "ai.db")
    store.save_takeaways("dashboard", "latest", 3, {"status": "ok", "takeaways": []})
    assert store.get_takeaways("dashboard", "latest", 3) == {"status": "ok", "takeaways": []}
    assert store.get_takeaways("spend", "latest", 3) is None
    assert store.get_takeaways("dashboard", "all", 3) is None
    assert store.get_takeaways("dashboard", "latest", 4) is None


def test_saved_summary_keyed_by_call_version(tmp_path) -> None:
    """Summaries are kept per call ID, update time and conversation; lists survive the trip."""
    store = Store(tmp_path / "ai.db")
    store.save_summary("c1", "2026-10-12T10:00:00Z", "h1", "Booked a visit.", ["Greeted"], ["Slow"])
    saved = store.get_summary("c1", "2026-10-12T10:00:00Z", "h1")
    assert saved == {"summary": "Booked a visit.", "went_well": ["Greeted"],
                     "could_be_better": ["Slow"]}
    assert store.get_summary("c1", "2026-10-13T10:00:00Z", "h1") is None
    assert store.get_summary("c1", "2026-10-12T10:00:00Z", "h2") is None


def test_cost_log_rows_are_kept(tmp_path) -> None:
    """Saving results never removes cost log rows."""
    store = Store(tmp_path / "ai.db")
    store.add_cost("claude-sonnet-5-6", "question", 10, 5, 0.01, None)
    store.save_reading("q", "latest", 1, {})
    store.save_takeaways("spend", "all", 1, {})
    store.save_summary("c", "t", "h", "s", [], [])
    assert len(store.list_costs()) == 1
