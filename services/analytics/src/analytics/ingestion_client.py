"""REST client Analytics uses to read data from the Ingestion service.

Analytics owns no data (research.md, "How Analytics reads data"): it fetches call
versions, campaigns and locations from Ingestion on each request.
"""

from typing import Any
from urllib.parse import quote

import httpx

READ_TIMEOUT_SECONDS = 10.0
UNAVAILABLE_MESSAGE = "The dashboard can't reach the data right now. Please try again in a minute."


class IngestionUnavailable(Exception):
    """Raised when Ingestion cannot be reached, times out, or answers with a server error."""


class IngestionClient:
    """Reads stored data from the Ingestion service over HTTP."""

    def __init__(self, base_url: str, timeout: float = READ_TIMEOUT_SECONDS) -> None:
        """Create the client.

        Args:
            base_url: Base URL of the Ingestion service, e.g. http://localhost:8001.
            timeout: Seconds to wait for each request.
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def _get_list(self, path: str) -> list[dict[str, Any]]:
        """GET a JSON list from Ingestion.

        Args:
            path: Path on the Ingestion service, e.g. "/campaigns".

        Returns:
            The decoded JSON list.

        Raises:
            IngestionUnavailable: On connection failure, timeout or a 5xx answer.
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(f"{self.base_url}{path}")
        except httpx.HTTPError as exc:
            raise IngestionUnavailable(UNAVAILABLE_MESSAGE) from exc
        if response.status_code >= 500:
            raise IngestionUnavailable(UNAVAILABLE_MESSAGE)
        response.raise_for_status()
        return response.json()

    async def fetch_call_versions(self) -> list[dict[str, Any]]:
        """Return every stored call version.

        Returns:
            Call versions as dictionaries (contracts/ingestion.openapi.yaml CallVersion).
        """
        return await self._get_list("/call-versions")

    async def fetch_campaigns(self) -> list[dict[str, Any]]:
        """Return every stored campaign.

        Returns:
            Campaigns as dictionaries.
        """
        return await self._get_list("/campaigns")

    async def fetch_locations(self) -> list[dict[str, Any]]:
        """Return every stored location.

        Returns:
            Locations as dictionaries.
        """
        return await self._get_list("/locations")

    async def fetch_conversations(self) -> list[dict[str, Any]]:
        """Return every stored conversation (spec 3).

        Returns:
            Conversations as dictionaries: call_id, steps (list), objection_raised, transcript.
        """
        return await self._get_list("/conversations")

    async def fetch_agents(self) -> list[dict[str, Any]]:
        """Return every stored agent (spec 3).

        Returns:
            Agents as dictionaries: agent_id, name (or None), type ("human" or "ai").
        """
        return await self._get_list("/agents")

    async def get_conversation(self, call_id: str) -> dict[str, Any] | None:
        """Return one call's conversation, or None when it has none (spec 4).

        Args:
            call_id: The call ID; sent as one URL path segment.

        Returns:
            The conversation, or None on 404.

        Raises:
            IngestionUnavailable: On connection failure, timeout or a 5xx answer.
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/conversations/{quote(call_id, safe='')}")
        except httpx.HTTPError as exc:
            raise IngestionUnavailable(UNAVAILABLE_MESSAGE) from exc
        if response.status_code == 404:
            return None
        if response.status_code >= 500:
            raise IngestionUnavailable(UNAVAILABLE_MESSAGE)
        response.raise_for_status()
        return response.json()
