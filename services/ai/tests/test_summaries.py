"""AI call summaries with the fake client (spec 4 task T053; research R10)."""

import asyncio

import httpx
import pytest
import respx
from fakes import QueueModelClient, failure, parsed_result

from ai.budget import Budget
from ai.clients import IngestionClient
from ai.config import Settings
from ai.feature_call import CAP_MESSAGE, FeatureError
from ai.models import CallSummaryRequest
from ai.store import Store
from ai.summaries import (
    NO_CALL_MESSAGE,
    NO_CONVERSATION_MESSAGE,
    UNUSABLE_MESSAGE,
    ModelSummary,
    conversation_hash,
    summarise_call,
)

A = "http://analytics.test"
I = "http://ingestion.test"
KEY = "sk-ant-test-secret-value"
HASH = "hash-5f2e9c-SECRET"
TRACKING = "+1-555-0100"
OLD = "2026-10-12T09:00:00Z"
NEW = "2026-10-13T09:00:00Z"


def version(updated_at, outcome="booked"):
    """One call version with the fields Ingestion returns."""
    return {"call_id": "c_1", "started_at": "2026-10-12T08:00:00Z",
            "ended_at": "2026-10-12T08:05:14Z", "duration_seconds": 314,
            "caller_number_hash": HASH, "tracking_number": TRACKING, "campaign_id": "cmp_1",
            "marketing_channel": "social", "location_id": "loc_1", "answered": True,
            "outcome": outcome, "revenue_usd": 340.0, "agent_id": "agt_25",
            "updated_at": updated_at}


CONVERSATION = {"call_id": "c_1", "steps": ["greeting", "needs", "booking"],
                "objection_raised": True, "transcript": "Agent: Hi! Caller: I need a plumber."}
GOOD = ModelSummary(summary="The caller booked a plumber after a price question.",
                    went_well=["Quick greeting", "Clear booking"],
                    could_be_better=["Explain pricing earlier"])


def _setup(tmp_path, key=KEY, offset=0.0):
    """Settings, store and budget."""
    settings = Settings(api_key=key, db_path=tmp_path / "ai.db", spend_offset_usd=offset,
                        analytics_url=A, ingestion_url=I)
    store = Store(settings.db_path)
    return settings, store, Budget(store, settings.judge_limit_usd, settings.project_cap_usd,
                                   offset)


def _backends(versions=None, conversation=CONVERSATION):
    """Mock the call's versions, its conversation and the agents."""
    respx.get(f"{I}/call-versions", params={"call_id": "c_1"}).mock(
        return_value=httpx.Response(200, json=versions if versions is not None
                                    else [version(NEW, "booked"), version(OLD, None)]))
    respx.get(f"{I}/conversations/c_1").mock(return_value=httpx.Response(
        200, json=conversation) if conversation else httpx.Response(
        404, json={"message": "No conversation data for this call.", "details": None}))
    respx.get(f"{I}/agents").mock(return_value=httpx.Response(
        200, json=[{"agent_id": "agt_25", "name": "AI Assistant 1", "type": "ai"}]))


def run(tmp_path, model, setup=None, call_id="c_1"):
    """Run summarise_call once."""
    settings, store, budget = setup or _setup(tmp_path)
    return asyncio.run(summarise_call(
        settings=settings, store=store, budget=budget, model=model,
        ingestion=IngestionClient(I), request=CallSummaryRequest(call_id=call_id)))


@respx.mock
def test_latest_version_and_only_allowed_fields(tmp_path) -> None:
    """The newest version is used; the prompt holds only the allowed fields."""
    _backends()
    model = QueueModelClient([parsed_result(GOOD)])
    result = run(tmp_path, model)
    assert result.updated_at == NEW
    request = model.requests[0]
    text = request["system"] + request["prompt"]
    for expected in ("I need a plumber", "greeting", "objection", "booked", "314", "ai"):
        assert expected in text
    for secret in (HASH, TRACKING, KEY, "cmp_1", "loc_1", "340"):
        assert secret not in text
    assert HASH not in result.model_dump_json() and TRACKING not in result.model_dump_json()
    assert request["max_tokens"] == 800


@respx.mock
def test_output_lists_hold_one_to_three_items(tmp_path) -> None:
    """Lists come back with 1 to 3 items; longer lists are cut to 3."""
    _backends()
    long = ModelSummary(summary="S.", went_well=["a", "b", "c", "d"], could_be_better=["x"])
    result = run(tmp_path, QueueModelClient([parsed_result(long)]))
    assert result.went_well == ["a", "b", "c"] and result.could_be_better == ["x"]


@respx.mock
def test_saved_per_call_version(tmp_path) -> None:
    """A repeat is cached at $0; a newer version calls the model again."""
    _backends()
    setup = _setup(tmp_path)
    model = QueueModelClient([parsed_result(GOOD), parsed_result(GOOD)])
    first = run(tmp_path, model, setup=setup)
    again = run(tmp_path, model, setup=setup)
    assert (first.cached, again.cached, again.cost_usd) == (False, True, 0)
    assert again.summary == first.summary and len(model.requests) == 1
    _backends(versions=[version("2026-10-14T09:00:00Z"), version(NEW)])
    newer = run(tmp_path, model, setup=setup)
    assert (newer.cached, len(model.requests)) == (False, 2)


@respx.mock
def test_new_conversation_for_same_version_is_summarised_again(tmp_path) -> None:
    """Re-uploading conversations can change a transcript without a new call version. The saved
    summary would then describe a transcript that is no longer on screen, so a changed
    transcript, step list or objection flag calls the model again (found by end-to-end
    testing: uploading rewritten transcripts kept the old summaries)."""
    _backends()
    setup = _setup(tmp_path)
    model = QueueModelClient([parsed_result(GOOD)] * 4)
    run(tmp_path, model, setup=setup)
    _backends(conversation={**CONVERSATION, "transcript": "Agent: Hello. Caller: My AC is broken."})
    changed = run(tmp_path, model, setup=setup)
    assert (changed.cached, len(model.requests)) == (False, 2)
    assert "My AC is broken" in model.requests[1]["prompt"]
    _backends(conversation={**CONVERSATION, "transcript": "Agent: Hello. Caller: My AC is broken.",
                            "objection_raised": False})
    assert run(tmp_path, model, setup=setup).cached is False
    assert run(tmp_path, model, setup=setup).cached is True
    assert len(model.requests) == 3


def test_old_summary_table_is_replaced_once(tmp_path) -> None:
    """A database from before the fix has call_summaries without conversation_hash; the store
    drops that cache table on open and creates the new one (nothing else is touched)."""
    import sqlite3
    db = tmp_path / "ai.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE call_summaries (call_id TEXT NOT NULL, updated_at TEXT NOT NULL,"
                     " summary TEXT NOT NULL, went_well TEXT NOT NULL, could_be_better TEXT NOT NULL,"
                     " created_at TEXT NOT NULL, PRIMARY KEY (call_id, updated_at))")
        conn.execute("INSERT INTO call_summaries VALUES ('c_1', ?, 'old', '[]', '[]', 'x')", (NEW,))
    store = Store(db)
    assert store.get_summary("c_1", NEW, "anything") is None
    with sqlite3.connect(db) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(call_summaries)")]
    assert "conversation_hash" in columns


@respx.mock
def test_not_found_errors(tmp_path) -> None:
    """No conversation and an unknown call are 404 with plain messages; no model call."""
    _backends(conversation=None)
    model = QueueModelClient([])
    with pytest.raises(FeatureError) as err:
        run(tmp_path, model)
    assert (err.value.status, err.value.message) == (404, NO_CONVERSATION_MESSAGE)
    assert NO_CONVERSATION_MESSAGE == "No conversation data for this call."
    _backends(versions=[])
    with pytest.raises(FeatureError) as err:
        run(tmp_path, model)
    assert (err.value.status, err.value.message) == (404, NO_CALL_MESSAGE)
    assert NO_CALL_MESSAGE == "No call with this ID."
    assert model.requests == []


@pytest.mark.parametrize("outcome", [failure("refusal"), failure("max_tokens"),
                                     parsed_result(ModelSummary(summary="S.", went_well=[],
                                                                could_be_better=["x"]))])
@respx.mock
def test_unusable_answer_is_502_with_cost_logged(tmp_path, outcome) -> None:
    """A refused, cut-off or empty answer is 502; the cost is still logged, nothing saved."""
    _backends()
    setup = _setup(tmp_path)
    with pytest.raises(FeatureError) as err:
        run(tmp_path, QueueModelClient([outcome]), setup=setup)
    assert (err.value.status, err.value.message) == (502, UNUSABLE_MESSAGE)
    assert UNUSABLE_MESSAGE == "The AI couldn't summarise this call. Try again."
    costs = setup[1].list_costs()
    assert [(c.purpose, c.call_id) for c in costs] == [("call_summary", "c_1")]
    assert setup[1].get_summary("c_1", NEW, conversation_hash(CONVERSATION)) is None


@respx.mock
def test_no_key_and_cap(tmp_path) -> None:
    """No key: 'AI summaries are off…'. Cap: the cap message."""
    _backends()
    with pytest.raises(FeatureError) as err:
        run(tmp_path, None, setup=_setup(tmp_path, key=None))
    assert (err.value.status, err.value.message) == (
        409, "AI summaries are off. Add a Claude key to turn them on.")
    (tmp_path / "cap").mkdir()
    with pytest.raises(FeatureError) as err:
        run(tmp_path, QueueModelClient([]), setup=_setup(tmp_path / "cap", offset=250.0))
    assert (err.value.status, err.value.message) == (409, CAP_MESSAGE)
