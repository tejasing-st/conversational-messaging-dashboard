"""FastAPI application for the AI service (port 8003).

The AI service is the only holder of the Claude key (read from ``.env`` or the environment).
Every other page works without it. Run with: ``uv run uvicorn ai.main:app``.
"""

from fastapi import FastAPI

from ai.api import router
from ai.budget import Budget
from ai.clients import AnalyticsClient, IngestionClient
from ai.config import Settings, load_settings
from ai.errors import install_error_handlers
from ai.model_client import AnthropicModelClient, ModelClient
from ai.store import Store


def create_app(settings: Settings | None = None,
               model_client: ModelClient | None = None) -> FastAPI:
    """Build the AI service app.

    Args:
        settings: Settings; defaults to load_settings() (environment, then .env).
        model_client: Model client; defaults to the real Anthropic client when a key is set.
            Tests pass a fake.

    Returns:
        The configured FastAPI application.
    """
    settings = settings or load_settings()
    app = FastAPI(
        title="AI Service",
        version="0.1.0",
        description="Runs the optional AI judge and transcript rewrite; keeps the AI cost log.",
    )
    store = Store(settings.db_path)
    app.state.settings = settings
    app.state.store = store
    app.state.budget = Budget(store, settings.judge_limit_usd, settings.project_cap_usd,
                              settings.spend_offset_usd)
    if model_client is None and settings.ai_enabled:
        model_client = AnthropicModelClient(settings.api_key or "", settings.model)
    app.state.model_client = model_client
    app.state.analytics = AnalyticsClient(settings.analytics_url)
    app.state.ingestion = IngestionClient(settings.ingestion_url)
    install_error_handlers(app)

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        """Report that the service is running."""
        return {"status": "ok"}

    app.include_router(router)
    return app


app = create_app()
