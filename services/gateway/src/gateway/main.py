"""FastAPI application for the Gateway (port 8000).

The gateway is the only API the UI calls (Constitution Principle II). It forwards
requests to the owning backend service and returns the response unchanged.
Run with: ``uv run uvicorn gateway.main:app``.
"""

import os

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from gateway.errors import install_error_handlers
from gateway.routes import Backends, router

DEFAULT_INGESTION_URL = "http://localhost:8001"
DEFAULT_ANALYTICS_URL = "http://localhost:8002"
DEFAULT_AI_URL = "http://localhost:8003"
HEALTH_TIMEOUT_SECONDS = 2.0


def create_app(ingestion_url: str | None = None, analytics_url: str | None = None,
               ai_url: str | None = None) -> FastAPI:
    """Build the gateway app.

    Args:
        ingestion_url: Base URL of Ingestion; defaults to INGESTION_URL or port 8001.
        analytics_url: Base URL of Analytics; defaults to ANALYTICS_URL or port 8002.
        ai_url: Base URL of the AI service (spec 3); defaults to AI_URL or port 8003.

    Returns:
        The configured FastAPI application.
    """
    app = FastAPI(
        title="Call Dashboard Gateway",
        version="0.1.0",
        description="Single API for the dashboard UI; forwards to backend services.",
    )
    app.state.backends = Backends(
        ingestion=(ingestion_url or os.environ.get("INGESTION_URL", DEFAULT_INGESTION_URL)),
        analytics=(analytics_url or os.environ.get("ANALYTICS_URL", DEFAULT_ANALYTICS_URL)),
        ai=(ai_url or os.environ.get("AI_URL", DEFAULT_AI_URL)),
    )
    # The UI runs on a different local port, so the browser needs CORS permission.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)

    @app.get("/api/health", tags=["health"])
    async def health() -> dict:
        """Report gateway status and whether each backend service answers."""
        services = {}
        async with httpx.AsyncClient(timeout=HEALTH_TIMEOUT_SECONDS) as client:
            for name, base in app.state.backends.as_dict().items():
                try:
                    resp = await client.get(f"{base}/health")
                    services[name] = "ok" if resp.status_code == 200 else "unavailable"
                except httpx.HTTPError:
                    services[name] = "unavailable"
        return {"status": "ok", "services": services}

    app.include_router(router)
    return app


app = create_app()
