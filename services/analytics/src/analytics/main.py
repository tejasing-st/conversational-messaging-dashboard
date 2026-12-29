"""FastAPI application for the Analytics service (port 8002).

Analytics stores no data. It reads call versions, campaigns and locations from the
Ingestion service over REST and computes dashboard metrics and call history.
Run with: ``uv run uvicorn analytics.main:app``.
"""

import os

from fastapi import FastAPI

from analytics.api import router
from analytics.errors import install_error_handlers
from analytics.ingestion_client import IngestionClient

DEFAULT_INGESTION_URL = "http://localhost:8001"


def create_app(ingestion_url: str | None = None) -> FastAPI:
    """Build the Analytics app.

    Args:
        ingestion_url: Base URL of the Ingestion service; defaults to INGESTION_URL or
            http://localhost:8001.

    Returns:
        The configured FastAPI application.
    """
    app = FastAPI(
        title="Analytics Service",
        version="0.1.0",
        description="Computes dashboard metrics and call history from Ingestion data.",
    )
    app.state.ingestion = IngestionClient(
        ingestion_url or os.environ.get("INGESTION_URL", DEFAULT_INGESTION_URL)
    )
    install_error_handlers(app)

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        """Report that the service is running."""
        return {"status": "ok"}

    app.include_router(router)
    return app


app = create_app()
