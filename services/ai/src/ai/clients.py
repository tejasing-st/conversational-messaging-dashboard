"""REST clients the AI service uses to read figures and call data (spec 3 R9, spec 4 R1).

The AI service owns no call data: it asks Analytics for the judge sample, query answers and page
figures, and Ingestion for the data state, call versions, conversations and agents.
"""

from typing import Any
from urllib.parse import quote

import httpx

READ_TIMEOUT_SECONDS = 10.0
# Page figures for takeaways: a large dataset with several pages asked at once can take longer
# than 10 s in Analytics. The gateway gives AI features 60 s, so 30 s still leaves room for Claude.
PAGE_VIEW_TIMEOUT_SECONDS = 30.0


class ServiceUnavailable(Exception):
    """Raised when a backend service cannot be reached; carries the service name."""

    def __init__(self, service: str) -> None:
        """Create the error.

        Args:
            service: "Analytics", "Ingestion" or "Claude".
        """
        super().__init__(service)
        self.service = service


class QueryRejected(Exception):
    """Raised when Analytics rejects a structured question (422); carries its plain message."""


async def _send(method: str, base_url: str, path: str, service: str,
                params: dict[str, str] | None = None, body: Any = None,
                timeout: float = READ_TIMEOUT_SECONDS) -> httpx.Response:
    """Send one request to a backend, raising ServiceUnavailable when it can't be reached."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            return await client.request(method, f"{base_url.rstrip('/')}{path}", params=params,
                                        json=body)
    except httpx.HTTPError as error:
        raise ServiceUnavailable(service) from error


async def _get(base_url: str, path: str, service: str,
               params: dict[str, str] | None = None,
               timeout: float = READ_TIMEOUT_SECONDS) -> Any:
    """GET JSON from a backend, raising ServiceUnavailable on failure."""
    response = await _send("GET", base_url, path, service, params=params, timeout=timeout)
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

    async def query_options(self) -> dict[str, Any]:
        """Return the allowed list, known names and data range (spec 4)."""
        return await _get(self.base_url, "/query/options", "Analytics")

    async def query(self, structured: dict[str, Any]) -> dict[str, Any]:
        """Compute the answer to a structured question (spec 4).

        Raises:
            QueryRejected: When Analytics rejects the question (422), with its message.
            ServiceUnavailable: When Analytics can't be reached or fails.
        """
        response = await _send("POST", self.base_url, "/query", "Analytics", body=structured)
        if response.status_code == 422:
            try:
                message = response.json().get("message") or "The question could not be read."
            except ValueError:
                message = "The question could not be read."
            raise QueryRejected(message)
        if response.status_code != 200:
            raise ServiceUnavailable("Analytics")
        return response.json()

    async def metrics_summary(self, version_mode: str) -> dict[str, Any]:
        """Return the Dashboard figures for one version mode (spec 4 takeaways)."""
        return await _get(self.base_url, "/metrics/summary", "Analytics",
                          params={"version_mode": version_mode}, timeout=PAGE_VIEW_TIMEOUT_SECONDS)

    async def metrics_spend(self, version_mode: str) -> dict[str, Any]:
        """Return the Spend page figures for one version mode (spec 4 takeaways)."""
        return await _get(self.base_url, "/metrics/spend", "Analytics",
                          params={"version_mode": version_mode}, timeout=PAGE_VIEW_TIMEOUT_SECONDS)

    async def metrics_agents(self, version_mode: str) -> dict[str, Any]:
        """Return the Agents page figures for one version mode (takeaways)."""
        return await _get(self.base_url, "/metrics/agents", "Analytics",
                          params={"version_mode": version_mode}, timeout=PAGE_VIEW_TIMEOUT_SECONDS)

    async def metrics_paths(self, version_mode: str, agent_type: str = "all") -> dict[str, Any]:
        """Return the Paths page figures for one version mode and agent filter (takeaways)."""
        return await _get(self.base_url, "/metrics/paths", "Analytics",
                          params={"version_mode": version_mode, "agent_type": agent_type}, timeout=PAGE_VIEW_TIMEOUT_SECONDS)

    async def metrics_scoring(self, version_mode: str) -> dict[str, Any]:
        """Return the Scoring page figures for one version mode (takeaways)."""
        return await _get(self.base_url, "/metrics/scoring", "Analytics",
                          params={"version_mode": version_mode}, timeout=PAGE_VIEW_TIMEOUT_SECONDS)


class IngestionClient:
    """Reads call versions and conversations from Ingestion."""

    def __init__(self, base_url: str) -> None:
        """Create the client for an Ingestion base URL."""
        self.base_url = base_url

    async def call_versions(self, call_id: str | None = None) -> list[dict[str, Any]]:
        """Return every stored call version, or one call's versions oldest first."""
        params = {"call_id": call_id} if call_id is not None else None
        return await _get(self.base_url, "/call-versions", "Ingestion", params=params)

    async def data_state(self) -> dict[str, Any]:
        """Return the latest finished upload (spec 4 research R5)."""
        return await _get(self.base_url, "/data-state", "Ingestion")

    async def conversation(self, call_id: str) -> dict[str, Any] | None:
        """Return one call's conversation, or None when it has none (spec 4)."""
        response = await _send("GET", self.base_url,
                               f"/conversations/{quote(call_id, safe='')}", "Ingestion")
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise ServiceUnavailable("Ingestion")
        return response.json()

    async def agents(self) -> list[dict[str, Any]]:
        """Return every stored agent (spec 4 call summaries)."""
        return await _get(self.base_url, "/agents", "Ingestion")

    async def conversations(self) -> list[dict[str, Any]]:
        """Return every stored conversation."""
        return await _get(self.base_url, "/conversations", "Ingestion")
