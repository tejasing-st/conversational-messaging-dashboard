"""Running takeaways with the fake client (spec 4 task T044; research R9)."""

import asyncio
import json

import httpx
import pytest
import respx
from fakes import QueueModelClient, failure, parsed_result
from takeaway_views import agents_view, paths_view, scoring_view, spend_view, summary_view

from ai.budget import Budget
from ai.clients import AnalyticsClient, IngestionClient, ServiceUnavailable
from ai.config import Settings
from ai.feature_call import CAP_MESSAGE, FeatureError
from ai.models import TakeawaysRequest
from ai.store import Store
from ai.takeaways import Citation, ModelTakeaway, ModelTakeaways, run_takeaways

A = "http://analytics.test"
I = "http://ingestion.test"
KEY = "sk-ant-test-secret-value"


def good_dashboard() -> ModelTakeaways:
    """Three takeaways that pass the check against summary_view()."""
    return ModelTakeaways(takeaways=[
        ModelTakeaway(statement="You answered 81.2% of calls.", next_step="Staff peak hours.",
                      cited=[Citation(figure_id="answer_rate", shown_value="81.2%")]),
        ModelTakeaway(statement="Revenue was $123,457.", next_step="Push bookings.",
                      cited=[Citation(figure_id="total_revenue", shown_value="$123,457")]),
        ModelTakeaway(statement="Booked calls were 412.", next_step="Follow up leads.",
                      cited=[Citation(figure_id="outcome.booked.count", shown_value="412")]),
    ])


def _setup(tmp_path, key=KEY, offset=0.0):
    """Settings, store and budget."""
    settings = Settings(api_key=key, db_path=tmp_path / "ai.db", spend_offset_usd=offset,
                        analytics_url=A, ingestion_url=I)
    store = Store(settings.db_path)
    return settings, store, Budget(store, settings.judge_limit_usd, settings.project_cap_usd,
                                   offset)


def _backends(upload_id=3):
    """Mock data state and both page views."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": upload_id, "uploaded_at": "2026-12-01T00:00:00Z"}))
    summary = respx.get(f"{A}/metrics/summary").mock(
        return_value=httpx.Response(200, json=summary_view()))
    spend = respx.get(f"{A}/metrics/spend").mock(
        return_value=httpx.Response(200, json=spend_view()))
    return summary, spend


def run(tmp_path, model, page="dashboard", version_mode="latest", setup=None, agent_type="all"):
    """Run run_takeaways once."""
    settings, store, budget = setup or _setup(tmp_path)
    return asyncio.run(run_takeaways(
        settings=settings, store=store, budget=budget, model=model,
        analytics=AnalyticsClient(A), ingestion=IngestionClient(I),
        request=TakeawaysRequest(page=page, version_mode=version_mode, agent_type=agent_type)))


def test_page_must_be_a_figures_page() -> None:
    """Dashboard, Spend, Agents, Paths and Scoring are accepted; any other page is refused."""
    for page in ("dashboard", "spend", "agents", "paths", "scoring"):
        TakeawaysRequest(page=page, version_mode="latest")
    with pytest.raises(ValueError):
        TakeawaysRequest(page="upload", version_mode="latest")
    with pytest.raises(ValueError):
        TakeawaysRequest(page="paths", agent_type="robots")


@respx.mock
def test_fetches_matching_view_with_version_mode(tmp_path) -> None:
    """Dashboard reads /metrics/summary and Spend /metrics/spend, with the version mode."""
    summary, spend = _backends()
    result = run(tmp_path, QueueModelClient([parsed_result(good_dashboard())]),
                 version_mode="all")
    assert result.status == "ok" and len(result.takeaways) == 3
    assert summary.calls.last.request.url.params["version_mode"] == "all"
    run(tmp_path, QueueModelClient([parsed_result(ModelTakeaways(takeaways=[]))]), page="spend")
    assert spend.called


@respx.mock
def test_prompt_holds_only_flattened_figures(tmp_path) -> None:
    """The prompt has the page figures, never call rows, hashes or the key."""
    _backends()
    model = QueueModelClient([parsed_result(good_dashboard())])
    run(tmp_path, model)
    request = model.requests[0]
    text = request["system"] + request["prompt"]
    assert "answer_rate" in text and "Total calls" in text
    assert "SHOULD-NOT-APPEAR" not in text and KEY not in text
    assert request["max_tokens"] == 1500


@respx.mock
def test_ok_is_saved_and_reused(tmp_path) -> None:
    """A repeat on the same page, mode and data state is cached at $0."""
    _backends()
    setup = _setup(tmp_path)
    model = QueueModelClient([parsed_result(good_dashboard()) for _ in range(3)])
    first = run(tmp_path, model, setup=setup)
    again = run(tmp_path, model, setup=setup)
    assert (first.cached, again.cached, again.cost_usd) == (False, True, 0)
    assert again.takeaways == first.takeaways and len(model.requests) == 1
    run(tmp_path, model, version_mode="all", setup=setup)
    assert len(model.requests) == 2
    _backends(upload_id=4)
    run(tmp_path, model, setup=setup)
    assert len(model.requests) == 3


@pytest.mark.parametrize("outcome", [failure("refusal"),
                                     parsed_result(ModelTakeaways(takeaways=[]))])
@respx.mock
def test_unchecked_is_not_saved_so_next_press_retries(tmp_path, outcome) -> None:
    """Unchecked results are returned but not saved; the cost is logged."""
    _backends()
    setup = _setup(tmp_path)
    model = QueueModelClient([outcome, parsed_result(good_dashboard())])
    first = run(tmp_path, model, setup=setup)
    assert first.status == "unchecked" and first.takeaways == []
    assert [r.purpose for r in setup[1].list_costs()] == ["insights"]
    second = run(tmp_path, model, setup=setup)
    assert (second.status, second.cached, len(model.requests)) == ("ok", False, 2)


@respx.mock
def test_no_key_cap_and_analytics_down(tmp_path) -> None:
    """No key and the cap are 409; Analytics down is ServiceUnavailable("Analytics")."""
    _backends()
    with pytest.raises(FeatureError) as err:
        run(tmp_path, None, setup=_setup(tmp_path, key=None))
    assert err.value.message == "AI takeaways are off. Add a Claude key to turn them on."
    (tmp_path / "cap").mkdir()
    with pytest.raises(FeatureError) as err:
        run(tmp_path, QueueModelClient([]), setup=_setup(tmp_path / "cap", offset=249.999))
    assert (err.value.status, err.value.message) == (409, CAP_MESSAGE)
    respx.get(f"{A}/metrics/summary").mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(ServiceUnavailable) as down:
        run(tmp_path, QueueModelClient([]))
    assert down.value.service == "Analytics"


@respx.mock
def test_page_with_no_data_makes_no_call(tmp_path) -> None:
    """With no calls loaded there are no figures, so nothing is sent (409)."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": None, "uploaded_at": None}))
    respx.get(f"{A}/metrics/summary").mock(return_value=httpx.Response(
        200, json=summary_view(has_data=False)))
    model = QueueModelClient([])
    with pytest.raises(FeatureError) as err:
        run(tmp_path, model)
    assert err.value.status == 409 and model.requests == []
    assert json.dumps(err.value.message)


def good_paths() -> ModelTakeaways:
    """Three takeaways that pass the check against paths_view()."""
    return ModelTakeaways(takeaways=[
        ModelTakeaway(statement="Calls that offer a booking book 69.2% of the time.",
                      next_step="Coach agents to offer a time.",
                      cited=[Citation(figure_id="step.offer_booking.with", shown_value="69.2%")]),
        ModelTakeaway(statement="The overall booking rate is 30.5%.", next_step="Track weekly.",
                      cited=[Citation(figure_id="overall.booking_rate", shown_value="30.5%")]),
        ModelTakeaway(statement="Other paths sit 30.5 points below average.",
                      next_step="Review those calls.",
                      cited=[Citation(figure_id="path.2.difference", shown_value="-30.5 pts")]),
    ])


@respx.mock
def test_new_pages_read_their_own_views(tmp_path) -> None:
    """Agents, Paths (with its agent filter) and Scoring each read their Analytics view."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": 3, "uploaded_at": "2026-12-01T00:00:00Z"}))
    agents = respx.get(f"{A}/metrics/agents").mock(return_value=httpx.Response(200, json=agents_view()))
    paths = respx.get(f"{A}/metrics/paths").mock(return_value=httpx.Response(200, json=paths_view()))
    scoring = respx.get(f"{A}/metrics/scoring").mock(
        return_value=httpx.Response(200, json=scoring_view()))
    empty = ModelTakeaways(takeaways=[])
    run(tmp_path, QueueModelClient([parsed_result(empty)]), page="agents", version_mode="all")
    assert agents.calls.last.request.url.params["version_mode"] == "all"
    result = run(tmp_path, QueueModelClient([parsed_result(good_paths())]), page="paths",
                 agent_type="ai")
    assert result.status == "ok" and len(result.takeaways) == 3
    assert paths.calls.last.request.url.params["agent_type"] == "ai"
    model = QueueModelClient([parsed_result(empty)])
    run(tmp_path, model, page="scoring")
    assert scoring.called and "Scoring page" in model.requests[0]["system"]


@respx.mock
def test_paths_takeaways_are_saved_per_agent_filter(tmp_path) -> None:
    """Saved Paths takeaways for AI agents are not reused for human agents."""
    respx.get(f"{I}/data-state").mock(return_value=httpx.Response(
        200, json={"upload_id": 3, "uploaded_at": "2026-12-01T00:00:00Z"}))
    respx.get(f"{A}/metrics/paths").mock(return_value=httpx.Response(200, json=paths_view()))
    setup = _setup(tmp_path)
    first = run(tmp_path, QueueModelClient([parsed_result(good_paths())]), page="paths",
                agent_type="ai", setup=setup)
    again = run(tmp_path, QueueModelClient([]), page="paths", agent_type="ai", setup=setup)
    assert first.cached is False and again.cached is True and again.cost_usd == 0.0
    other = QueueModelClient([parsed_result(good_paths())])
    human = run(tmp_path, other, page="paths", agent_type="human", setup=setup)
    assert human.cached is False and len(other.requests) == 1
