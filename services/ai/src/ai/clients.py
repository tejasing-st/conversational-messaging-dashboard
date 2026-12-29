"""REST clients the AI service uses to read the judge sample and call data (spec 3 R9).

The AI service owns no call data: it asks Analytics for the judge sample and Ingestion for
call versions and conversations.
"""

from typing import Any

import httpx

READ_TIMEOUT_SECONDS = 10.0


class ServiceUnavailable(Exception):
    """Raised when a backend service cannot be reached; carries the service name."""

    def __init__(self, service: str) -> None:
        """Create the error.

        Args:
            service: "Analytics", "Ingestion" or "Claude".
        """
        super().__init__(service)
        self.service = service


async def _get(base_url: str, path: str, service: str) -> Any:
    """GET JSON from a backend, raising ServiceUnavailable on failure."""
    try:
        async with httpx.AsyncClient(timeout=READ_TIMEOUT_SECONDS) as client:
            response = await client.get(f"{base_url.rstrip('/')}{path}")
    except httpx.HTTPError as error:
        raise ServiceUnavailable(service) from error
    if response.status_code != 200:
        raise ServiceUnavailable(service)
    return response.json()


class AnalyticsClient:
    """Reads the judge sample from Analytics."""

    def __init__(self, base_url: str) -> None:
        """Create the client for an Analytics base URL."""
        self.base_url = base_url

    async def judge_sample(self) -> list[dict[str, Any]]:
        """Return the current judge sample (latest versions, balanced by band)."""
        return await _get(self.base_url, "/scoring/judge-sample", "Analytics")


class IngestionClient:
    """Reads call versions and conversations from Ingestion."""

    def __init__(self, base_url: str) -> None:
        """Create the client for an Ingestion base URL."""
        self.base_url = base_url

    async def call_versions(self) -> list[dict[str, Any]]:
        """Return every stored call version."""
        return await _get(self.base_url, "/call-versions", "Ingestion")

    async def conversations(self) -> list[dict[str, Any]]:
        """Return every stored conversation."""
        return await _get(self.base_url, "/conversations", "Ingestion")
