"""AiStatus.cap_reached (spec 4 task T014; research R13, analysis I1)."""

from fakes import FakeModelClient
from fastapi.testclient import TestClient

from ai.config import Settings
from ai.main import create_app


def _client(tmp_path, offset: float = 0.0) -> TestClient:
    """An AI service client with a key and the given outside spend."""
    settings = Settings(api_key="sk-ant-test", db_path=tmp_path / "ai.db",
                        spend_offset_usd=offset)
    app = create_app(settings=settings, model_client=FakeModelClient())
    return TestClient(app)


def test_judge_limit_alone_does_not_set_cap_reached(tmp_path) -> None:
    """$15 of judge spend sets limit_reached but not cap_reached."""
    client = _client(tmp_path)
    client.app.state.store.add_cost("claude-sonnet-5-6", "judge", 1, 1, 15.0, None)
    body = client.get("/ai/status").json()
    assert body["limit_reached"] is True
    assert body["cap_reached"] is False


def test_cap_reached_counts_outside_spend(tmp_path) -> None:
    """Logged spend plus outside spend at $250 sets cap_reached."""
    client = _client(tmp_path, offset=249.0)
    assert client.get("/ai/status").json()["cap_reached"] is False
    client.app.state.store.add_cost("claude-sonnet-5-6", "question", 1, 1, 1.0, None)
    assert client.get("/ai/status").json()["cap_reached"] is True
