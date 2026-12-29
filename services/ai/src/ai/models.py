"""Response models for the AI service (spec 3 data-model.md "Response shapes (AI service)")."""

from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field


class Problem(BaseModel):
    """Shared error shape for all services."""

    message: str
    details: dict[str, Any] | None = None


# Cost-log purposes in report order, with the plain labels the AI spend page shows (spec 4 R12).
PURPOSE_LABELS: dict[str, str] = {
    "judge": "AI judge",
    "rewrite": "Transcript rewrite",
    "question": "Questions",
    "insights": "AI takeaways",
    "call_summary": "Call summaries",
}


class AiStatus(BaseModel):
    """Whether AI is on and how much has been spent. Never includes the key."""

    ai_enabled: bool = Field(description="True when a Claude key is configured")
    model: str
    judge_spend_usd: float
    judge_limit_usd: float
    total_spend_usd: float = Field(description="Spend logged by the app plus the offset")
    project_cap_usd: float
    limit_reached: bool = Field(description="Judge limit or project cap reached")
    cap_reached: bool = Field(
        default=False,
        description="Logged spend plus outside spend has reached the $250 cap (spec 4). Spec 4 "
                    "buttons use this, not limit_reached, which also covers the $15 judge limit")
    message: str | None = None


class Verdict(BaseModel):
    """A stored judge verdict for one call in the current sample."""

    call_id: str
    updated_at: str
    rule_band: str
    status: str = Field(description='"scored" or "failed"')
    judge_band: str | None = None
    reason: str


class JudgeSummary(BaseModel):
    """Stored verdicts for the current sample; Analytics works out the agreement rate."""

    ai_enabled: bool
    has_run: bool
    sample_size: int
    verdicts: list[Verdict]
    judge_spend_usd: float
    judge_limit_usd: float
    message: str | None = None


class JudgeRunResult(BaseModel):
    """Result of one judge run."""

    scored_now: int
    skipped_cached: int
    failed_now: int
    run_cost_usd: float = Field(description="0 when every call was already judged")
    judge_spend_usd: float
    judge_limit_usd: float
    limit_reached: bool
    message: str | None = None


class CostLogEntry(BaseModel):
    """One logged AI call."""

    id: int
    at: str
    model: str
    purpose: str = Field(
        description='"judge", "rewrite", "question", "insights" or "call_summary"')
    input_tokens: int
    output_tokens: int
    cost_usd: float
    call_id: str | None = None

    @computed_field(description="Plain label for the purpose, e.g. \"AI takeaways\"")
    @property
    def purpose_label(self) -> str:
        """The purpose's plain label from PURPOSE_LABELS, or the purpose itself if unknown.

        Returns:
            The label the AI spend page shows.
        """
        return PURPOSE_LABELS.get(self.purpose, self.purpose)


# --- spec 4: questions (data-model.md QuestionRequest / QuestionResult) ---------------------


class QuestionRequest(BaseModel):
    """A marketer's question plus the version mode the page shows."""

    question: str = Field(description="1 to 500 characters after trimming")
    version_mode: Literal["latest", "all"] = Field(
        "latest", description="The reading's default unless the question names a version mode")


class UnknownName(BaseModel):
    """A name from the question that isn't in the data, with up to 3 close names."""

    field: str = Field(description='Filter field, e.g. "channels"')
    name: str
    suggestions: list[str] = Field(default_factory=list, max_length=3)


class QuestionResult(BaseModel):
    """What the AI read from a question and, when answered, the computed answer."""

    status: Literal["answered", "unsupported", "unknown_names", "unreadable"]
    structured: dict[str, Any] | None = Field(
        None, description="The StructuredQuestion sent to Analytics; set when answered")
    answer: dict[str, Any] | None = Field(
        None, description="Analytics' QueryAnswer; set when answered")
    notes: list[str] = Field(default_factory=list,
                             description="How vague words were read")
    unknown_names: list[UnknownName] = Field(default_factory=list)
    message: str | None = None
    examples: list[str] = Field(default_factory=list)
    cached: bool = False
    cost_usd: float = 0.0


# --- spec 4: AI spend report (data-model.md SpendReport) -----------------------------------


class BreakdownRow(BaseModel):
    """Spend for one purpose or one model."""

    key: str
    label: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float = Field(description="Rounded to the cent")


class SpendReport(BaseModel):
    """What AI has cost so far, against the $250 cap (spec 4 F11)."""

    as_of: str = Field(description="When the report was built (UTC)")
    logged_usd: float = Field(description="Sum of the cost log, rounded to the cent")
    outside_usd: float = Field(description="AI_SPEND_OFFSET_USD: spend outside the app")
    total_usd: float = Field(description="Logged plus outside")
    cap_usd: float
    left_usd: float = Field(description="Cap minus total, never below 0")
    by_purpose: list[BreakdownRow] = Field(
        description="All five purposes in fixed order, zeros where unused")
    by_model: list[BreakdownRow] = Field(description="Cost descending")
    recent: list[CostLogEntry] = Field(description="The 20 newest entries")


# --- spec 4: AI takeaways (data-model.md TakeawaysRequest / TakeawaysResult) ----------------


class TakeawaysRequest(BaseModel):
    """Which page to write takeaways for, and the version mode it shows."""

    page: Literal["dashboard", "spend", "agents", "paths", "scoring"]
    version_mode: Literal["latest", "all"] = "latest"
    agent_type: Literal["all", "human", "ai"] = Field(
        "all", description="Paths page only: whose calls the page shows (all, human or AI agents)")


class TakeawayFigure(BaseModel):
    """A page figure a takeaway is based on, as the takeaway shows it."""

    label: str
    shown_value: str


class Takeaway(BaseModel):
    """One checked takeaway: a statement, a next step and the figures behind it."""

    statement: str
    next_step: str
    figures: list[TakeawayFigure] = Field(min_length=1)


class TakeawaysResult(BaseModel):
    """3 to 5 checked takeaways, or `unchecked` when fewer than 3 passed the check."""

    status: Literal["ok", "unchecked"]
    takeaways: list[Takeaway] = Field(default_factory=list)
    dropped: int = Field(0, description="Takeaways removed by the check")
    message: str | None = None
    cached: bool = False
    cost_usd: float = 0.0


# --- spec 4: call summaries (data-model.md CallSummaryRequest / CallSummary) ----------------


class CallSummaryRequest(BaseModel):
    """Which call to summarise."""

    call_id: str = Field(min_length=1)


class CallSummary(BaseModel):
    """An AI summary of one call version: what happened, what went well, what could improve."""

    call_id: str
    updated_at: str = Field(description="The call version the summary is for")
    summary: str = Field(description="1 to 2 sentences")
    went_well: list[str] = Field(min_length=1, max_length=3)
    could_be_better: list[str] = Field(min_length=1, max_length=3)
    cached: bool = False
    cost_usd: float = 0.0
