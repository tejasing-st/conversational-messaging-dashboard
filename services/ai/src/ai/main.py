"""FastAPI application for the AI service (port 8003).

The AI service is the only holder of the Claude key (read from ``.env`` or the environment).
Every other page works without it. Run with: ``uv run uvicorn ai.main:app``.
"""

from fastapi import FastAPI

from ai.errors import install_error_handlers


def create_app() -> FastAPI:
    """Build the AI service app.

    Returns:
        The configured FastAPI application.
    """
    app = FastAPI(
        title="AI Service",
        version="0.1.0",
        description="Runs the optional AI judge and transcript rewrite; keeps the AI cost log.",
    )
    install_error_handlers(app)

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        """Report that the service is running."""
        return {"status": "ok"}

    return app


app = create_app()
