"""FastAPI application for the Ingestion service (port 8001).

Ingestion validates uploaded CSV files and owns all stored data (call versions,
campaigns, locations, uploads). Run with: ``uv run uvicorn ingestion.main:app``.
"""

from pathlib import Path

from fastapi import FastAPI

from ingestion.api import router
from ingestion.errors import install_error_handlers
from ingestion.store import Store, db_path_from_env


def create_app(db_path: Path | str | None = None) -> FastAPI:
    """Build the Ingestion app.

    Args:
        db_path: SQLite file to use; defaults to INGESTION_DB_PATH or the service's data
            folder.

    Returns:
        The configured FastAPI application.
    """
    app = FastAPI(
        title="Ingestion Service",
        version="0.1.0",
        description="Validates CSV uploads and stores call versions, campaigns and locations.",
    )
    app.state.store = Store(db_path or db_path_from_env())
    install_error_handlers(app)

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        """Report that the service is running."""
        return {"status": "ok"}

    app.include_router(router)
    return app


app = create_app()
