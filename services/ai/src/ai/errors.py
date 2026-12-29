"""Error handling that returns every error in the shared Problem shape.

All services answer errors as ``{"message": str, "details": dict | null}`` (see
each service's openapi.json, Problem). Each service keeps its own copy of this module
because services must not import code from each other (Constitution Principle I).
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ProblemError(Exception):
    """An error to return to the caller as a Problem response."""

    def __init__(self, status_code: int, message: str, details: dict[str, Any] | None = None):
        """Create the error.

        Args:
            status_code: HTTP status code to return.
            message: Plain-language message for the marketer.
            details: Optional extra data, e.g. {"missing_columns": [...]}.
        """
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.details = details


def problem_response(
    status_code: int, message: str, details: dict[str, Any] | None = None
) -> JSONResponse:
    """Build a JSON response in the Problem shape.

    Args:
        status_code: HTTP status code.
        message: Plain-language message.
        details: Optional extra data.

    Returns:
        The JSON response.
    """
    return JSONResponse(status_code=status_code, content={"message": message, "details": details})


_STATUS_MESSAGES = {
    404: "That page or item was not found.",
    405: "That action is not allowed here.",
}


def install_error_handlers(app: FastAPI) -> None:
    """Make every error from the app use the Problem shape.

    Args:
        app: The FastAPI application.
    """

    @app.exception_handler(ProblemError)
    async def _problem(_: Request, exc: ProblemError) -> JSONResponse:
        """Return a ProblemError as-is."""
        return problem_response(exc.status_code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        """Return invalid input as 422 with a plain message naming the bad fields."""
        fields = [str(err["loc"][-1]) for err in exc.errors() if err.get("loc")]
        message = "Some of the information sent was not valid"
        if fields:
            message += f": {', '.join(sorted(set(fields)))}"
        return problem_response(422, message + ".", {"fields": sorted(set(fields))})

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Return framework HTTP errors (e.g. 404) in the Problem shape."""
        message = _STATUS_MESSAGES.get(exc.status_code, "Something went wrong.")
        return problem_response(exc.status_code, message)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        """Return unexpected failures as 500 with a plain message."""
        return problem_response(500, "Something went wrong on our side. Please try again.")
