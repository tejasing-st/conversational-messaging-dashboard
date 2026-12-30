"""SQLite storage for the AI service (spec 3 and spec 4 data-model.md).

Tables: the cost log, judge results, and the spec 4 saved answers (readings, takeaways, call
summaries). judge_results is keyed by (call_id, updated_at): a new verdict for the same call
version replaces the stored one, never adds a second row. The saved-answer tables work the same
way on their own keys. Cost log rows are never deleted.

Each cost-log row also records the prompt version, how long the call took and how it ended
(constitution IX), so answer quality can be tracked per purpose. Rows logged before these
columns existed keep NULLs; an older file gains the columns when it is opened.
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cost_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    model TEXT NOT NULL,
    purpose TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cost_usd REAL NOT NULL,
    call_id TEXT,
    prompt_version TEXT,
    latency_ms INTEGER,
    stop_reason TEXT
);
CREATE TABLE IF NOT EXISTS judge_results (
    call_id TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    status TEXT NOT NULL,
    band TEXT,
    reason TEXT NOT NULL,
    model TEXT,
    cost_usd REAL NOT NULL DEFAULT 0,
    at TEXT NOT NULL,
    PRIMARY KEY (call_id, updated_at)
);
CREATE TABLE IF NOT EXISTS saved_readings (
    question_key TEXT NOT NULL,
    version_mode TEXT NOT NULL,
    data_state INTEGER NOT NULL,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (question_key, version_mode, data_state)
);
CREATE TABLE IF NOT EXISTS takeaways (
    page TEXT NOT NULL,
    version_mode TEXT NOT NULL,
    data_state INTEGER NOT NULL,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (page, version_mode, data_state)
);
CREATE TABLE IF NOT EXISTS call_summaries (
    call_id TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    conversation_hash TEXT NOT NULL,
    summary TEXT NOT NULL,
    went_well TEXT NOT NULL,
    could_be_better TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (call_id, updated_at, conversation_hash)
);
"""


# Columns added to cost_log after its first release, with their SQL types.
_COST_LOG_ADDED = {"prompt_version": "TEXT", "latency_ms": "INTEGER", "stop_reason": "TEXT"}


def now_utc() -> str:
    """Current time as ISO 8601 UTC text ending in 'Z'."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def question_key(question: str) -> str:
    """Normalise question text for the saved-reading key: lower case, single spaces, trimmed."""
    return " ".join(question.lower().split())


def _state(data_state: int | None) -> int:
    """Store a null data state (nothing uploaded yet) as 0."""
    return data_state or 0


@dataclass(frozen=True)
class CostRow:
    """One logged AI call."""

    id: int
    at: str
    model: str
    purpose: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    call_id: str | None
    prompt_version: str | None = None
    latency_ms: int | None = None
    stop_reason: str | None = None


@dataclass(frozen=True)
class JudgeRow:
    """One stored judge verdict for a call version."""

    call_id: str
    updated_at: str
    status: str
    band: str | None
    reason: str
    model: str | None
    cost_usd: float
    at: str


class Store:
    """Reads and writes the AI service's SQLite file."""

    def __init__(self, db_path: Path | str) -> None:
        """Open (and create if needed) the database.

        Args:
            db_path: SQLite file path; parent folders are created if missing.
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            # call_summaries is a cache. Before conversation_hash was part of its key, a changed
            # transcript kept its old summary; such a table is dropped once and rebuilt.
            columns = [row[1] for row in conn.execute("PRAGMA table_info(call_summaries)")]
            if columns and "conversation_hash" not in columns:
                conn.execute("DROP TABLE call_summaries")
            conn.executescript(_SCHEMA)
            present = {row[1] for row in conn.execute("PRAGMA table_info(cost_log)")}
            for name, sql_type in _COST_LOG_ADDED.items():
                if name not in present:
                    conn.execute(f"ALTER TABLE cost_log ADD COLUMN {name} {sql_type}")

    def _connect(self) -> sqlite3.Connection:
        """Open a connection with rows readable by column name."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def add_cost(self, model: str, purpose: str, input_tokens: int, output_tokens: int,
                 cost_usd: float, call_id: str | None, *, prompt_version: str | None = None,
                 latency_ms: int | None = None, stop_reason: str | None = None) -> CostRow:
        """Log one AI call.

        Args:
            model: Model that served (this part of) the call.
            purpose: Cost-log purpose, e.g. "judge" or "call_summary".
            input_tokens: Input tokens used.
            output_tokens: Output tokens used.
            cost_usd: Cost in US dollars.
            call_id: The call the request was about, if any.
            prompt_version: Version of the prompt that was sent.
            latency_ms: How long the request took, in milliseconds.
            stop_reason: How the answer ended (end_turn, refusal, max_tokens, ...).

        Returns:
            The stored row.
        """
        at = now_utc()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO cost_log (at, model, purpose, input_tokens, output_tokens, cost_usd,"
                " call_id, prompt_version, latency_ms, stop_reason)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (at, model, purpose, input_tokens, output_tokens, cost_usd, call_id,
                 prompt_version, latency_ms, stop_reason),
            )
            row_id = int(cur.lastrowid)
        return CostRow(row_id, at, model, purpose, input_tokens, output_tokens, cost_usd, call_id,
                       prompt_version, latency_ms, stop_reason)

    def spend(self, purpose: str | None = None) -> float:
        """Total logged cost, for one purpose or all."""
        with self._connect() as conn:
            if purpose is None:
                row = conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM cost_log").fetchone()
            else:
                row = conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM cost_log "
                                   "WHERE purpose = ?", (purpose,)).fetchone()
        return float(row[0])

    def list_costs(self) -> list[CostRow]:
        """Every logged call, newest first."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM cost_log ORDER BY id DESC").fetchall()
        return [CostRow(**dict(row)) for row in rows]

    def save_result(self, call_id: str, updated_at: str, status: str, band: str | None,
                    reason: str, model: str | None, cost_usd: float) -> None:
        """Store a verdict, replacing any earlier one for the same call version."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO judge_results (call_id, updated_at, status, band, reason,"
                " model, cost_usd, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (call_id, updated_at, status, band, reason, model, cost_usd, now_utc()),
            )

    def get_results(self, keys: list[tuple[str, str]]) -> dict[tuple[str, str], JudgeRow]:
        """Stored verdicts for the given (call_id, updated_at) pairs."""
        wanted = set(keys)
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM judge_results").fetchall()
        out = {}
        for row in rows:
            key = (row["call_id"], row["updated_at"])
            if key in wanted:
                out[key] = JudgeRow(**dict(row))
        return out

    def count_results(self) -> int:
        """How many verdict rows are stored."""
        with self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM judge_results").fetchone()[0])

    # --- spec 4 saved answers -------------------------------------------------------

    def save_reading(self, question: str, version_mode: str, data_state: int | None,
                     result: dict) -> None:
        """Save a question's reading for one version mode and data state, replacing any."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO saved_readings (question_key, version_mode, data_state,"
                " result, created_at) VALUES (?, ?, ?, ?, ?)",
                (question_key(question), version_mode, _state(data_state), json.dumps(result),
                 now_utc()),
            )

    def get_reading(self, question: str, version_mode: str, data_state: int | None,
                    ) -> dict | None:
        """The saved reading for this question, version mode and data state, or None."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT result FROM saved_readings WHERE question_key = ? AND version_mode = ?"
                " AND data_state = ?",
                (question_key(question), version_mode, _state(data_state)),
            ).fetchone()
        return json.loads(row["result"]) if row else None

    def save_takeaways(self, page: str, version_mode: str, data_state: int | None,
                       result: dict) -> None:
        """Save checked takeaways for a page, version mode and data state, replacing any."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO takeaways (page, version_mode, data_state, result,"
                " created_at) VALUES (?, ?, ?, ?, ?)",
                (page, version_mode, _state(data_state), json.dumps(result), now_utc()),
            )

    def get_takeaways(self, page: str, version_mode: str, data_state: int | None,
                      ) -> dict | None:
        """The saved takeaways for this page, version mode and data state, or None."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT result FROM takeaways WHERE page = ? AND version_mode = ?"
                " AND data_state = ?",
                (page, version_mode, _state(data_state)),
            ).fetchone()
        return json.loads(row["result"]) if row else None

    def save_summary(self, call_id: str, updated_at: str, conversation_hash: str, summary: str,
                     went_well: list[str], could_be_better: list[str]) -> None:
        """Save a call summary for one call version and conversation, replacing any."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO call_summaries (call_id, updated_at, conversation_hash,"
                " summary, went_well, could_be_better, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (call_id, updated_at, conversation_hash, summary, json.dumps(went_well),
                 json.dumps(could_be_better), now_utc()),
            )

    def get_summary(self, call_id: str, updated_at: str, conversation_hash: str) -> dict | None:
        """The saved summary for this call version and conversation, or None."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM call_summaries WHERE call_id = ? AND updated_at = ?"
                " AND conversation_hash = ?",
                (call_id, updated_at, conversation_hash),
            ).fetchone()
        if row is None:
            return None
        return {"summary": row["summary"], "went_well": json.loads(row["went_well"]),
                "could_be_better": json.loads(row["could_be_better"])}
