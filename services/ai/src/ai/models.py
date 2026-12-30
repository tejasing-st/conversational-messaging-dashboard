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
# Purposes outside the five fixed spend-page rows; listed after them only when used.
OTHER_PURPOSE_LABELS: dict[str, str] = {"eval": "Model evaluation"}


def purpose_label(purpose: str) -> str:
    """Plain label for a cost-log purpose, or the purpose itself if unknown."""
    return PURPOSE_LABELS.get(purpose) or OTHER_PURPOSE_LABELS.get(purpose, purpose)


class AiStatus(BaseModel):
    """Whether AI is on and how much has been spent. Never includes the key."""

    ai_enabled: bool = Field(description="True when a Claude key is configured")
    model: str
    models: dict[str, str] = Field(
        default_factory=dict, description="Model used by each cost-log purpose")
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
    prompt_version: str | None = Field(
        default=None, description="Prompt version sent; empty for calls logged before v1.1.0")
    latency_ms: int | None = Field(default=None, description="How long the call took")
    stop_reason: str | None = Field(
        default=None, description="How the answer ended: end_turn, refusal, max_tokens, ...")

    @computed_field(description="Plain label for the purpose, e.g. \"AI takeaways\"")
    @property
    def purpose_label(self) -> str:
        """The purpose's plain label from PURPOSE_LABELS, or the purpose itself if unknown.

        Returns:
            The label the AI spend page shows.
        """
        return purpose_label(self.purpose)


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
    question: str | None = Field(
        None, description="The question this result answers, as the marketer wrote it")
    parts: list["QuestionResult"] = Field(
        default_factory=list,
        description="Results for the 2nd and 3rd questions when the message held several "
                    "(FR-302a); empty for one question")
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


class QualityRow(BaseModel):
    """Answer quality for one purpose, from calls logged with quality data (constitution IX)."""

    key: str
    label: str
    calls: int = Field(description="Calls logged with quality data")
    unusable: int = Field(description="Calls whose answer did not end normally (not end_turn)")
    avg_seconds: float | None = Field(description="Average call time; empty with no data")
    prompt_versions: list[str] = Field(description="Prompt versions seen, sorted")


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
    quality: list[QualityRow] = Field(
        default_factory=list,
        description="Per purpose present in the log: unusable answers, average time, prompts")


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


# --- model evaluation (constitution IX; spec 4 FR-327) ---------------------------------------


class EvalRequest(BaseModel):
    """Which models to run the golden set on."""

    models: list[str] = Field(min_length=1, max_length=3,
                              description="Model IDs from the price table, e.g. claude-haiku-5-5")


class EvalCase(BaseModel):
    """One golden case's result on one model."""

    model: str
    purpose: str = Field(description='"question", "call_summary", "judge" or "insights"')
    case: str = Field(description="The question, call ID or page")
    passed: bool
    note: str = Field(description="What was expected and what came back")


class EvalRow(BaseModel):
    """Pass count, cost and time for one model and purpose."""

    model: str
    purpose: str
    cases: int
    passed: int
    cost_usd: float = Field(description="Rounded to a tenth of a cent")
    avg_seconds: float | None


class EvalReport(BaseModel):
    """The golden set's results per model (constitution IX)."""

    rows: list[EvalRow]
    cases: list[EvalCase]
    total_cost_usd: float
