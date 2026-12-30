"""Reading a marketer's question with Claude (spec 4 task T020; research R6).

Every test uses the fake model client and mocked Analytics and Ingestion.
"""

import asyncio
import json

import httpx
import pytest
import respx
from fakes import QueueModelClient, failure, parsed_result

from ai.budget import Budget
from ai.clients import AnalyticsClient, IngestionClient
from ai.config import Settings
from ai.feature_call import CAP_MESSAGE, FeatureError
from ai.models import QuestionRequest
from ai.questions import (
    LENGTH_MESSAGE,
    UNREADABLE_MESSAGE,
    ModelFilters,
    ModelReading,
    ModelReadings,
    answer_question,
)
from ai.store import Store

A = "http://analytics.test"
I = "http://ingestion.test"
KEY = "sk-ant-test-secret-value"
OPTIONS = {
    "metrics": [{"key": "booking_rate", "label": "Booking rate", "kind": "percent",
                 "denominator_label": "answered calls", "description": "Booked out of answered"},
                {"key": "calls", "label": "Calls", "kind": "count", "denominator_label": None,
                 "description": "Number of calls"}],
    "groupings": [{"key": "none", "label": "No grouping"}, {"key": "channel", "label": "Channel"}],
    "campaigns": [{"key": "cmp_social", "label": "Social Ads"}],
    "channels": [{"key": "social", "label": "Social"}, {"key": "paid_search",
                                                         "label": "Paid Search"}],
    "locations": [{"key": "loc_1", "label": "Downtown"}],
    "agents": [{"key": "agt_25", "label": "Maria Lopez"}],
    "agent_types": [{"key": "human", "label": "Human"}, {"key": "ai", "label": "AI"},
                    {"key": "unknown", "label": "Type unknown"}],
    "outcomes": [{"key": "booked", "label": "Booked"},
                 {"key": "not_qualified", "label": "Not qualified"}],
    "data_range": {"start": "2026-10-10", "end": "2026-10-12"},
    "examples": ["Which channel had the highest booking rate?", "Example two?", "Example three?"],
}
ANSWER = {"reading": "Booking rate · grouped by channel", "rows": [], "has_rows": True,
          "notes": []}


def reading(**kwargs) -> ModelReading:
    """A supported reading with sensible defaults."""
    base = {"supported": True, "metric": "booking_rate", "group_by": "channel", "sort": "highest",
            "notes": ["I read 'best' as booking rate."]}
    base.update(kwargs)
    return ModelReading(**base)


def _setup(tmp_path, key=KEY, offset=0.0):
    """Settings, store and budget for one test."""
    settings = Settings(api_key=key, db_path=tmp_path / "ai.db", spend_offset_usd=offset,
                        analytics_url=A, ingestion_url=I)
    store = Store(settings.db_path)
    budget = Budget(store, settings.judge_limit_usd, settings.project_cap_usd, offset)
    return settings, store, budget


def _backends(upload_id=7):
    """Mock Analytics and Ingestion; return the POST /query route."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": upload_id, "uploaded_at": "2026-12-01T00:00:00Z"}))
    respx.get(f"{A}/query/options").mock(return_value=httpx.Response(200, json=OPTIONS))
    return respx.post(f"{A}/query").mock(return_value=httpx.Response(200, json=ANSWER))


def ask(tmp_path, model, question="Which channel is best?", version_mode="latest", setup=None):
    """Run answer_question once."""
    settings, store, budget = setup or _setup(tmp_path)
    return asyncio.run(answer_question(
        settings=settings, store=store, budget=budget, model=model,
        analytics=AnalyticsClient(A), ingestion=IngestionClient(I),
        request=QuestionRequest(question=question, version_mode=version_mode)))


@respx.mock
def test_answered_resolves_names_and_calls_query(tmp_path) -> None:
    """Names become keys, POST /query gets the StructuredQuestion, and notes pass through."""
    route = _backends()
    model = QueueModelClient([parsed_result(ModelReadings(questions=[reading(
        filters=ModelFilters(channels=["paid search"], campaigns=["social ads"],
                             agent_types=["Human"], outcomes=["not qualified"]))]))])
    result = ask(tmp_path, model)
    assert result.status == "answered"
    sent = json.loads(route.calls.last.request.content)
    assert sent["metric"] == "booking_rate" and sent["group_by"] == "channel"
    assert sent["filters"]["channels"] == ["paid_search"]
    assert sent["filters"]["campaigns"] == ["cmp_social"]
    assert sent["filters"]["agent_types"] == ["human"]
    assert sent["filters"]["outcomes"] == ["not_qualified"]
    assert sent["version_mode"] == "latest"
    assert result.structured == sent
    assert result.answer == ANSWER
    assert result.notes == ["I read 'best' as booking rate."]
    assert result.cached is False and result.cost_usd > 0
    assert model.requests[0]["max_tokens"] == 1000


@respx.mock
def test_page_version_mode_is_default_and_question_can_override(tmp_path) -> None:
    """The request's version mode is used unless the reading names one."""
    route = _backends()
    ask(tmp_path, QueueModelClient([parsed_result(ModelReadings(questions=[reading()]))]), version_mode="all")
    assert json.loads(route.calls.last.request.content)["version_mode"] == "all"
    ask(tmp_path, QueueModelClient([parsed_result(ModelReadings(questions=[reading(version_mode="all")]))]),
        question="Calls across every version", version_mode="latest")
    assert json.loads(route.calls.last.request.content)["version_mode"] == "all"


@respx.mock
def test_unsupported_gives_message_and_examples_without_query(tmp_path) -> None:
    """An unsupported reading returns a message and 3 examples; no answer is computed."""
    route = _backends()
    model = QueueModelClient([parsed_result(ModelReadings(questions=[ModelReading(
        supported=False, reason="I can only read figures, not change campaigns.")]))])
    result = ask(tmp_path, model, question="delete the Social Ads campaign")
    assert result.status == "unsupported"
    assert "can't answer that yet" in result.message
    assert "not change campaigns" in result.message
    assert result.examples == OPTIONS["examples"]
    assert result.answer is None and not route.called


@respx.mock
def test_unknown_names_give_suggestions_without_query(tmp_path) -> None:
    """Unknown filter names are listed with close suggestions; no answer is computed."""
    route = _backends()
    model = QueueModelClient([parsed_result(ModelReadings(questions=[reading(
        filters=ModelFilters(channels=["Socail", "Billboards"]))]))])
    result = ask(tmp_path, model)
    assert result.status == "unknown_names"
    assert [u.model_dump() for u in result.unknown_names] == [
        {"field": "channels", "name": "Socail", "suggestions": ["Social"]},
        {"field": "channels", "name": "Billboards", "suggestions": []},
    ]
    assert result.message and not route.called


@pytest.mark.parametrize("outcome", [failure("refusal"), failure("max_tokens"),
                                     parsed_result(None)])
@respx.mock
def test_unreadable_is_logged_and_not_saved(tmp_path, outcome) -> None:
    """A refusal, cut-off answer or wrong shape is unreadable; cost logged, nothing saved."""
    _backends()
    setup = _setup(tmp_path)
    result = ask(tmp_path, QueueModelClient([outcome]), setup=setup)
    assert (result.status, result.message) == ("unreadable", UNREADABLE_MESSAGE)
    store = setup[1]
    assert [row.purpose for row in store.list_costs()] == ["question"]
    assert store.get_reading("Which channel is best?", "latest", 7) is None


@respx.mock
def test_metric_outside_the_list_is_unreadable(tmp_path) -> None:
    """A metric, grouping or sort the list doesn't have is unreadable."""
    _backends()
    for bad in ({"metric": "profit"}, {"group_by": "region"}, {"sort": "random"}):
        result = ask(tmp_path, QueueModelClient([parsed_result(ModelReadings(questions=[reading(**bad)]))]))
        assert result.status == "unreadable"


@respx.mock
def test_saved_reading_is_reused_until_data_or_mode_changes(tmp_path) -> None:
    """Same text (any case/spacing), mode and data state: no model call, answer recomputed."""
    route = _backends()
    setup = _setup(tmp_path)
    model = QueueModelClient([parsed_result(ModelReadings(questions=[reading()])), parsed_result(ModelReadings(questions=[reading()])),
                              parsed_result(ModelReadings(questions=[reading()]))])
    first = ask(tmp_path, model, setup=setup)
    again = ask(tmp_path, model, question="  which CHANNEL   is best? ", setup=setup)
    assert len(model.requests) == 1
    assert (again.cached, again.cost_usd, again.status) == (True, 0, "answered")
    assert again.structured == first.structured and route.call_count == 2
    ask(tmp_path, model, version_mode="all", setup=setup)
    assert len(model.requests) == 2
    _backends(upload_id=8)
    ask(tmp_path, model, setup=setup)
    assert len(model.requests) == 3


@pytest.mark.parametrize("text", ["", "   ", "x" * 501])
def test_length_limits_give_422_without_call(tmp_path, text) -> None:
    """Empty text or more than 500 characters is refused with no model call."""
    model = QueueModelClient([])
    with pytest.raises(FeatureError) as err:
        ask(tmp_path, model, question=text)
    assert (err.value.status, err.value.message) == (422, LENGTH_MESSAGE)
    assert LENGTH_MESSAGE == "Questions can be up to 500 characters."
    assert model.requests == []


@respx.mock
def test_prompt_holds_list_names_and_range_but_no_secrets(tmp_path) -> None:
    """The prompt has the allowed list, known names and data range; never the key or a hash."""
    _backends()
    model = QueueModelClient([parsed_result(ModelReadings(questions=[reading()]))])
    ask(tmp_path, model)
    text = model.requests[0]["system"] + model.requests[0]["prompt"]
    for expected in ("booking_rate", "Booking rate", "channel", "Social Ads", "Downtown",
                     "Maria Lopez", "2026-10-10", "2026-10-12", "Which channel is best?"):
        assert expected in text
    assert KEY not in text
    assert "caller" not in text.lower() and "tracking" not in text.lower()


@respx.mock
def test_prompt_tells_model_to_pass_unknown_names_through(tmp_path) -> None:
    """A name outside the known list is copied as written, not refused, so the app can suggest
    the closest names (found in the T069 quickstart run: the model answered 'unsupported')."""
    _backends()
    model = QueueModelClient([parsed_result(ModelReadings(questions=[reading()]))])
    ask(tmp_path, model)
    system = model.requests[0]["system"]
    assert "isn't in the known names" in system
    assert "copy it as written" in system
    assert "Don't set supported to false for an unknown name" in system


@respx.mock
def test_no_key_and_cap_are_409(tmp_path) -> None:
    """No key: 'AI questions are off…'. Cap reached: the cap message. Nothing logged."""
    _backends()
    with pytest.raises(FeatureError) as err:
        ask(tmp_path, None, setup=_setup(tmp_path, key=None))
    assert (err.value.status, err.value.message) == (
        409, "AI questions are off. Add a Claude key to turn them on.")
    (tmp_path / "cap").mkdir(exist_ok=True)
    setup = _setup(tmp_path / "cap", offset=250.0)
    with pytest.raises(FeatureError) as err:
        ask(tmp_path, QueueModelClient([]), setup=setup)
    assert (err.value.status, err.value.message) == (409, CAP_MESSAGE)
    assert setup[1].list_costs() == []
