"""HTTP routes for the Ingestion service.

Read endpoints (T015) are internal: only Analytics calls them; the gateway does not
expose them. The upload endpoint (T037) is reached by the UI through the gateway.
"""

from fastapi import APIRouter, File, Query, Request, UploadFile

from ingestion.errors import ProblemError
from ingestion.models import (
    Agent,
    CallVersion,
    Campaign,
    Conversation,
    FileType,
    Location,
    Problem,
    UploadMode,
    UploadSummary,
)
from ingestion.store import Store
from ingestion.validation import FileRejected, validate_file

router = APIRouter()

MAX_ISSUES_RETURNED = 100


def _store(request: Request) -> Store:
    """Return the app's store.

    Args:
        request: The incoming request.

    Returns:
        The Store attached to the app.
    """
    return request.app.state.store


@router.get("/call-versions", response_model=list[CallVersion], tags=["data"])
def list_call_versions(request: Request) -> list[CallVersion]:
    """Return every stored call version (read by Analytics)."""
    return _store(request).list_call_versions()


@router.get("/campaigns", response_model=list[Campaign], tags=["data"])
def list_campaigns(request: Request) -> list[Campaign]:
    """Return every stored campaign."""
    return _store(request).list_campaigns()


@router.get("/locations", response_model=list[Location], tags=["data"])
def list_locations(request: Request) -> list[Location]:
    """Return every stored location."""
    return _store(request).list_locations()


@router.get("/conversations", response_model=list[Conversation], tags=["data"])
def list_conversations(request: Request) -> list[Conversation]:
    """Return every stored conversation (read by Analytics; spec 3)."""
    return _store(request).list_conversations()


@router.get("/agents", response_model=list[Agent], tags=["data"])
def list_agents(request: Request) -> list[Agent]:
    """Return every stored agent (read by Analytics; spec 3)."""
    return _store(request).list_agents()


@router.post(
    "/uploads/{file_type}",
    response_model=UploadSummary,
    responses={422: {"model": Problem, "description": "File rejected or invalid input"}},
    tags=["uploads"],
)
async def upload_file(
    request: Request,
    file_type: FileType,
    mode: UploadMode = Query(..., description="merge adds to stored data; replace clears it"),
    file: UploadFile = File(..., description="The CSV file"),
) -> UploadSummary:
    """Check and load one CSV file (spec FR-001 to FR-007).

    The whole file is rejected with a 422 Problem if it is empty, not a CSV, or missing
    required columns; nothing is changed in that case. Otherwise valid rows are loaded in one
    transaction and the summary lists the first 100 issues, with issues_total counting all.
    """
    content = await file.read()
    try:
        validated = validate_file(content, file_type)
    except FileRejected as rejected:
        raise ProblemError(422, rejected.message, rejected.details) from rejected
    store = _store(request)
    upload_id = store.load_upload(file_type, mode, validated)
    record = store.get_upload(upload_id)
    issues = store.list_issues(upload_id)
    return UploadSummary(
        **record.model_dump(),
        issues_total=len(issues),
        issues=issues[:MAX_ISSUES_RETURNED],
    )
