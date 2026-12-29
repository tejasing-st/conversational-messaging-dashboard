"""REST client Analytics uses to read the AI judge's stored verdicts (spec 3).

Analytics reads GET /ai/judge-summary and works out the agreement rate itself. The AI service
is optional: if it cannot be reached, answers with an error or times out, the client returns
None and the Scoring page still shows the rule bands (FR-223).
"""

from typing import Any

import httpx

READ_TIMEOUT_SECONDS = 10.0


class AiClient:
    """Reads the judge summary from the AI service over HTTP."""

    def __init__(self, base_url: str, timeout: float = READ_TIMEOUT_SECONDS) -> None:
        """Create the client.

        Args:
            base_url: Base URL of the AI service, e.g. http://localhost:8003.
            timeout: Seconds to wait for the request.
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def fetch_judge_summary(self) -> dict[str, Any] | None:
        """Return the JudgeSummary JSON, or None when the AI service is unavailable.

        Returns:
            The decoded summary, or None on connection failure, timeout or a non-200 answer.
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(f"{self.base_url}/ai/judge-summary")
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        return response.json()
