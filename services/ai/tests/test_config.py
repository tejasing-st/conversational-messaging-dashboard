"""Config tests (spec 3 task T043; research R10; FR-224)."""

from ai.config import load_settings

KEY = "sk-ant-test-not-a-real-key-123"


def test_key_from_environment(tmp_path) -> None:
    """ANTHROPIC_API_KEY in the environment turns AI on."""
    settings = load_settings({"ANTHROPIC_API_KEY": KEY}, env_file=tmp_path / "missing.env")
    assert settings.ai_enabled is True
    assert settings.api_key == KEY


def test_key_from_env_file(tmp_path) -> None:
    """With no environment variable the key is read from the .env file (quotes stripped)."""
    env_file = tmp_path / ".env"
    env_file.write_text(f'# comment\nexport ANTHROPIC_API_KEY="{KEY}"\nOTHER=1\n')
    settings = load_settings({}, env_file=env_file)
    assert settings.api_key == KEY


def test_environment_wins_over_file(tmp_path) -> None:
    """A variable already in the environment wins over the .env file."""
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=from-file\n")
    settings = load_settings({"ANTHROPIC_API_KEY": KEY}, env_file=env_file)
    assert settings.api_key == KEY


def test_no_key_means_ai_off(tmp_path) -> None:
    """No key anywhere → ai_enabled false."""
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=\n")
    settings = load_settings({}, env_file=env_file)
    assert settings.ai_enabled is False


def test_other_settings_and_defaults(tmp_path) -> None:
    """Model, offset and URLs come from the environment with defaults."""
    settings = load_settings({"AI_SPEND_OFFSET_USD": "12.5", "AI_MODEL": "claude-sonnet-5-6"},
                             env_file=tmp_path / "x.env")
    assert settings.model == "claude-sonnet-5-6"
    assert settings.spend_offset_usd == 12.5
    assert settings.judge_limit_usd == 15.0
    assert settings.project_cap_usd == 250.0
    assert settings.analytics_url == "http://localhost:8002"
    assert settings.ingestion_url == "http://localhost:8001"


def test_key_never_in_repr(tmp_path) -> None:
    """The key does not appear in the settings' repr or str."""
    settings = load_settings({"ANTHROPIC_API_KEY": KEY}, env_file=tmp_path / "x.env")
    assert KEY not in repr(settings)
    assert KEY not in str(settings)
