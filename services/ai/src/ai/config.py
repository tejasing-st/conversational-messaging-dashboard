"""Settings for the AI service (spec 3 research R10; FR-224).

The Claude key comes from ANTHROPIC_API_KEY in the environment or, when that is unset, from
the repository's .env file (gitignored). A variable already in the environment wins. The key is
kept out of repr and str and is never logged or returned by any route.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"
DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "ai.db"
DEFAULT_MODEL = "claude-sonnet-5-6"
JUDGE_LIMIT_USD = 15.0
PROJECT_CAP_USD = 250.0


@dataclass(frozen=True)
class Settings:
    """AI service settings. The key is excluded from repr."""

    api_key: str | None = field(repr=False)
    model: str = DEFAULT_MODEL
    analytics_url: str = "http://localhost:8002"
    ingestion_url: str = "http://localhost:8001"
    db_path: Path = DEFAULT_DB_PATH
    spend_offset_usd: float = 0.0
    judge_limit_usd: float = JUDGE_LIMIT_USD
    project_cap_usd: float = PROJECT_CAP_USD

    @property
    def ai_enabled(self) -> bool:
        """True when a Claude key is configured."""
        return bool(self.api_key)

    def __str__(self) -> str:
        """Same as repr, so the key never shows."""
        return repr(self)


def read_env_file(path: Path) -> dict[str, str]:
    """Read KEY=VALUE lines from a .env file without running it.

    Blank lines and comments are skipped; a leading "export " and surrounding quotes are
    removed.

    Args:
        path: The .env file; a missing file gives an empty result.

    Returns:
        The values by name.
    """
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        name, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[name.strip()] = value
    return values


def load_settings(env: Mapping[str, str] | None = None,
                  env_file: Path = DEFAULT_ENV_FILE) -> Settings:
    """Build settings from the environment, falling back to the .env file.

    Args:
        env: Environment to read (defaults to os.environ).
        env_file: The .env file to read for values missing from the environment.

    Returns:
        The settings.
    """
    env = os.environ if env is None else env
    file_values = read_env_file(env_file)

    def get(name: str, default: str = "") -> str:
        """Value from the environment, then the .env file, then the default."""
        value = env.get(name)
        if value is None or value == "":
            value = file_values.get(name, default)
        return value or default

    return Settings(
        api_key=get("ANTHROPIC_API_KEY") or None,
        model=get("AI_MODEL", DEFAULT_MODEL),
        analytics_url=get("ANALYTICS_URL", "http://localhost:8002"),
        ingestion_url=get("INGESTION_URL", "http://localhost:8001"),
        db_path=Path(get("AI_DB_PATH", str(DEFAULT_DB_PATH))),
        spend_offset_usd=float(get("AI_SPEND_OFFSET_USD", "0") or 0),
    )
