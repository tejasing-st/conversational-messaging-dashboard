"""SQLite storage for the Ingestion service.

Ingestion is the only service that stores data (Constitution Principle I). Tables follow
specs/001-call-data-dashboard/data-model.md: call versions keyed by (call_id, updated_at),
campaigns keyed by campaign_id, locations keyed by location_id, uploads and upload issues.
Spec 3 adds conversations keyed by call_id and agents keyed by agent_id
(specs/003-agent-analysis-scoring/data-model.md).
"""

import os
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from ingestion.models import (
    Agent,
    CallVersion,
    Campaign,
    Conversation,
    DataState,
    FileType,
    Location,
    Severity,
    UploadIssue,
    UploadMode,
    UploadRecord,
)
from ingestion.validation import ValidatedFile

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "ingestion.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS call_versions (
    call_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT NOT NULL,
    duration_seconds INTEGER NOT NULL,
    caller_number_hash TEXT NOT NULL,
    tracking_number TEXT NOT NULL,
    campaign_id TEXT,
    marketing_channel TEXT NOT NULL,
    location_id TEXT NOT NULL,
    answered INTEGER NOT NULL,
    outcome TEXT,
    revenue_usd REAL,
    agent_id TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (call_id, updated_at)
);
CREATE TABLE IF NOT EXISTS campaigns (
    campaign_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    channel TEXT NOT NULL,
    daily_budget_usd REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS locations (
    location_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    timezone TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    call_id TEXT PRIMARY KEY,
    steps TEXT NOT NULL,
    objection_raised INTEGER NOT NULL,
    transcript TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS agents (
    agent_id TEXT PRIMARY KEY,
    name TEXT,
    type TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS uploads (
    upload_id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_type TEXT NOT NULL,
    mode TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    rows_loaded INTEGER NOT NULL DEFAULT 0,
    rows_ignored_as_repeats INTEGER NOT NULL DEFAULT 0,
    rows_skipped INTEGER NOT NULL DEFAULT 0,
    warnings INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS upload_issues (
    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
    upload_id INTEGER NOT NULL REFERENCES uploads(upload_id),
    row_number INTEGER,
    severity TEXT NOT NULL,
    reason TEXT NOT NULL
);
"""

_CALL_COLUMNS = (
    "call_id", "started_at", "ended_at", "duration_seconds", "caller_number_hash",
    "tracking_number", "campaign_id", "marketing_channel", "location_id", "answered",
    "outcome", "revenue_usd", "agent_id", "updated_at",
)


def _ts(value: datetime) -> str:
    """Convert a datetime to the stored UTC text form.

    Args:
        value: A timezone-aware datetime.

    Returns:
        ISO 8601 UTC text ending in 'Z'.
    """
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def db_path_from_env() -> Path:
    """Return the database path from INGESTION_DB_PATH, or the default location.

    Returns:
        Path to the SQLite database file.
    """
    return Path(os.environ.get("INGESTION_DB_PATH", str(DEFAULT_DB_PATH)))


class Store:
    """Reads and writes Ingestion data in one SQLite file."""

    def __init__(self, db_path: Path | str) -> None:
        """Open (and create if needed) the database and its tables.

        Args:
            db_path: Path to the SQLite file; parent folders are created if missing.
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        """Open a new connection with rows readable by column name.

        Returns:
            A SQLite connection.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run a block of writes as one all-or-nothing transaction (FR-005a).

        Yields:
            A connection; everything done with it is committed together, or rolled
            back if the block raises.
        """
        conn = self._connect()
        try:
            conn.execute("BEGIN")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --- call versions -------------------------------------------------------------

    def insert_call_versions(self, conn: sqlite3.Connection, calls: Iterable[CallVersion]) -> None:
        """Insert call versions.

        Args:
            conn: Connection from transaction().
            calls: Call versions to insert; each (call_id, updated_at) must be new.
        """
        placeholders = ", ".join("?" for _ in _CALL_COLUMNS)
        conn.executemany(
            f"INSERT INTO call_versions ({', '.join(_CALL_COLUMNS)}) VALUES ({placeholders})",
            [
                (
                    c.call_id, _ts(c.started_at), _ts(c.ended_at), c.duration_seconds,
                    c.caller_number_hash, c.tracking_number, c.campaign_id,
                    c.marketing_channel.value, c.location_id, int(c.answered),
                    c.outcome.value if c.outcome else None, c.revenue_usd, c.agent_id,
                    _ts(c.updated_at),
                )
                for c in calls
            ],
        )

    def call_version_exists(
        self, conn: sqlite3.Connection, call_id: str, updated_at: datetime
    ) -> bool:
        """Check whether a call version with this identity is already stored.

        Args:
            conn: An open connection.
            call_id: The call ID.
            updated_at: The version's update time.

        Returns:
            True if (call_id, updated_at) is already stored.
        """
        row = conn.execute(
            "SELECT 1 FROM call_versions WHERE call_id = ? AND updated_at = ?",
            (call_id, _ts(updated_at)),
        ).fetchone()
        return row is not None

    def delete_all_call_versions(self, conn: sqlite3.Connection) -> None:
        """Delete every stored call version (used by Replace uploads).

        Args:
            conn: Connection from transaction().
        """
        conn.execute("DELETE FROM call_versions")

    def list_call_versions(self) -> list[CallVersion]:
        """Return every stored call version, ordered by call ID then update time.

        Returns:
            All call versions.
        """
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM call_versions ORDER BY call_id, updated_at"
            ).fetchall()
        return [CallVersion(**{k: row[k] for k in _CALL_COLUMNS}) for row in rows]

    def list_versions_of_call(self, call_id: str) -> list[CallVersion]:
        """Return one call's versions, oldest first (spec 4 contracts/ingestion.md).

        Args:
            call_id: The call ID.

        Returns:
            That call's versions; empty when the ID is unknown.
        """
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM call_versions WHERE call_id = ? ORDER BY updated_at", (call_id,)
            ).fetchall()
        return [CallVersion(**{k: row[k] for k in _CALL_COLUMNS}) for row in rows]

    # --- campaigns and locations ---------------------------------------------------

    def upsert_campaigns(self, conn: sqlite3.Connection, campaigns: Iterable[Campaign]) -> None:
        """Insert campaigns, overwriting any with the same campaign_id.

        Args:
            conn: Connection from transaction().
            campaigns: Campaigns to store.
        """
        conn.executemany(
            "INSERT OR REPLACE INTO campaigns (campaign_id, name, channel, daily_budget_usd) "
            "VALUES (?, ?, ?, ?)",
            [(c.campaign_id, c.name, c.channel.value, c.daily_budget_usd) for c in campaigns],
        )

    def delete_all_campaigns(self, conn: sqlite3.Connection) -> None:
        """Delete every stored campaign (used by Replace uploads).

        Args:
            conn: Connection from transaction().
        """
        conn.execute("DELETE FROM campaigns")

    def list_campaigns(self) -> list[Campaign]:
        """Return every stored campaign, ordered by campaign ID.

        Returns:
            All campaigns.
        """
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM campaigns ORDER BY campaign_id").fetchall()
        return [Campaign(**dict(row)) for row in rows]

    def upsert_locations(self, conn: sqlite3.Connection, locations: Iterable[Location]) -> None:
        """Insert locations, overwriting any with the same location_id.

        Args:
            conn: Connection from transaction().
            locations: Locations to store.
        """
        conn.executemany(
            "INSERT OR REPLACE INTO locations (location_id, name, timezone) VALUES (?, ?, ?)",
            [(loc.location_id, loc.name, loc.timezone) for loc in locations],
        )

    def delete_all_locations(self, conn: sqlite3.Connection) -> None:
        """Delete every stored location (used by Replace uploads).

        Args:
            conn: Connection from transaction().
        """
        conn.execute("DELETE FROM locations")

    def list_locations(self) -> list[Location]:
        """Return every stored location, ordered by location ID.

        Returns:
            All locations.
        """
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM locations ORDER BY location_id").fetchall()
        return [Location(**dict(row)) for row in rows]

    # --- conversations and agents (spec 3) -----------------------------------------

    def upsert_conversations(
        self, conn: sqlite3.Connection, conversations: Iterable[Conversation]
    ) -> None:
        """Insert conversations, overwriting any with the same call_id.

        Args:
            conn: Connection from transaction().
            conversations: Conversations to store; steps are kept '|'-joined.
        """
        conn.executemany(
            "INSERT OR REPLACE INTO conversations (call_id, steps, objection_raised, transcript) "
            "VALUES (?, ?, ?, ?)",
            [
                (c.call_id, "|".join(step.value for step in c.steps), int(c.objection_raised),
                 c.transcript)
                for c in conversations
            ],
        )

    def list_conversations(self) -> list[Conversation]:
        """Return every stored conversation, ordered by call ID.

        Returns:
            All conversations.
        """
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM conversations ORDER BY call_id").fetchall()
        return [
            Conversation(
                call_id=row["call_id"], steps=row["steps"].split("|"),
                objection_raised=bool(row["objection_raised"]), transcript=row["transcript"],
            )
            for row in rows
        ]

    def get_conversation(self, call_id: str) -> Conversation | None:
        """Return one call's conversation (spec 4 contracts/ingestion.md).

        Args:
            call_id: The call ID.

        Returns:
            The conversation, or None when the call has none.
        """
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE call_id = ?", (call_id,)
            ).fetchone()
        if row is None:
            return None
        return Conversation(call_id=row["call_id"], steps=row["steps"].split("|"),
                            objection_raised=bool(row["objection_raised"]),
                            transcript=row["transcript"])

    def upsert_agents(self, conn: sqlite3.Connection, agents: Iterable[Agent]) -> None:
        """Insert agents, overwriting any with the same agent_id.

        Args:
            conn: Connection from transaction().
            agents: Agents to store.
        """
        conn.executemany(
            "INSERT OR REPLACE INTO agents (agent_id, name, type) VALUES (?, ?, ?)",
            [(a.agent_id, a.name, a.type.value) for a in agents],
        )

    def list_agents(self) -> list[Agent]:
        """Return every stored agent, ordered by agent ID.

        Returns:
            All agents.
        """
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM agents ORDER BY agent_id").fetchall()
        return [Agent(**dict(row)) for row in rows]

    # --- uploads and issues --------------------------------------------------------

    def create_upload(self, conn: sqlite3.Connection, file_type: FileType, mode: UploadMode) -> int:
        """Create an upload record with zero counts.

        Args:
            conn: Connection from transaction().
            file_type: Kind of file uploaded.
            mode: Merge or replace.

        Returns:
            The new upload ID.
        """
        cur = conn.execute(
            "INSERT INTO uploads (file_type, mode, uploaded_at) VALUES (?, ?, ?)",
            (file_type.value, mode.value, _ts(datetime.now(timezone.utc))),
        )
        return int(cur.lastrowid)

    def add_issue(
        self,
        conn: sqlite3.Connection,
        upload_id: int,
        row_number: int | None,
        severity: Severity,
        reason: str,
    ) -> None:
        """Attach a skipped-row or warning issue to an upload.

        Args:
            conn: Connection from transaction().
            upload_id: The upload the issue belongs to.
            row_number: Spreadsheet line number, or None for file-level warnings.
            severity: Skipped or warning.
            reason: Plain-language explanation.
        """
        conn.execute(
            "INSERT INTO upload_issues (upload_id, row_number, severity, reason) "
            "VALUES (?, ?, ?, ?)",
            (upload_id, row_number, severity.value, reason),
        )

    def finish_upload(
        self,
        conn: sqlite3.Connection,
        upload_id: int,
        *,
        rows_loaded: int,
        rows_ignored_as_repeats: int,
        rows_skipped: int,
        warnings: int,
    ) -> None:
        """Record the final counts for an upload.

        Args:
            conn: Connection from transaction().
            upload_id: The upload to update.
            rows_loaded: Rows stored (including rows loaded with a warning).
            rows_ignored_as_repeats: Exact-repeat call rows ignored.
            rows_skipped: Invalid rows skipped.
            warnings: Rows loaded with a warning.
        """
        conn.execute(
            "UPDATE uploads SET rows_loaded = ?, rows_ignored_as_repeats = ?, rows_skipped = ?, "
            "warnings = ? WHERE upload_id = ?",
            (rows_loaded, rows_ignored_as_repeats, rows_skipped, warnings, upload_id),
        )

    def data_state(self) -> DataState:
        """Return the latest finished upload (spec 4 research R5).

        An upload row is written and finished in one transaction, so every stored row is a
        finished upload.

        Returns:
            The latest upload's ID and time, or nulls before any upload.
        """
        with self._connect() as conn:
            row = conn.execute(
                "SELECT upload_id, uploaded_at FROM uploads ORDER BY upload_id DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return DataState(upload_id=None, uploaded_at=None)
        return DataState(upload_id=row["upload_id"], uploaded_at=row["uploaded_at"])

    def get_upload(self, upload_id: int) -> UploadRecord:
        """Read one upload record.

        Args:
            upload_id: The upload ID.

        Returns:
            The stored upload record.

        Raises:
            KeyError: If no upload has this ID.
        """
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM uploads WHERE upload_id = ?", (upload_id,)
            ).fetchone()
        if row is None:
            raise KeyError(upload_id)
        return UploadRecord(**dict(row))

    def list_issues(self, upload_id: int) -> list[UploadIssue]:
        """Return all issues for an upload in the order they were added.

        Args:
            upload_id: The upload ID.

        Returns:
            The upload's issues.
        """
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT row_number, severity, reason FROM upload_issues "
                "WHERE upload_id = ? ORDER BY issue_id",
                (upload_id,),
            ).fetchall()
        return [UploadIssue(**dict(row)) for row in rows]

    # --- loading a validated upload ------------------------------------------------

    def load_upload(self, file_type: FileType, mode: UploadMode, validated: ValidatedFile) -> int:
        """Load a checked file as one all-or-nothing transaction (FR-005a).

        Replace first deletes every stored row of this file type (FR-003). Calls are added,
        ignoring exact repeats of (call_id, updated_at) already stored or earlier in the same
        file (FR-004); each loaded call whose campaign or location ID is not currently loaded
        gets a warning (FR-010a). Campaigns and locations are upserted in file order, so the
        last row for a repeated ID wins (FR-007b).

        Args:
            file_type: Kind of file.
            mode: Merge or replace.
            validated: Output of validation.validate_file for this file.

        Returns:
            The new upload ID. Read the counts with get_upload and issues with list_issues.
        """
        with self.transaction() as conn:
            upload_id = self.create_upload(conn, file_type, mode)
            issues = list(validated.issues)
            ignored = 0
            if file_type == FileType.calls:
                if mode == UploadMode.replace:
                    self.delete_all_call_versions(conn)
                to_insert, ignored, reference_issues = self._new_calls(conn, validated)
                issues.extend(reference_issues)
                self.insert_call_versions(conn, [call for _, call in to_insert])
                loaded_lines = {line for line, _ in to_insert}
            elif file_type == FileType.campaigns:
                if mode == UploadMode.replace:
                    self.delete_all_campaigns(conn)
                self.upsert_campaigns(conn, [record for _, record in validated.records])
                loaded_lines = {line for line, _ in validated.records}
            elif file_type == FileType.conversations:
                if mode == UploadMode.replace:
                    conn.execute("DELETE FROM conversations")
                self.upsert_conversations(conn, [record for _, record in validated.records])
                issues.extend(self._conversation_warnings(conn, validated))
                loaded_lines = {line for line, _ in validated.records}
            elif file_type == FileType.agents:
                if mode == UploadMode.replace:
                    conn.execute("DELETE FROM agents")
                self.upsert_agents(conn, [record for _, record in validated.records])
                loaded_lines = {line for line, _ in validated.records}
            else:
                if mode == UploadMode.replace:
                    self.delete_all_locations(conn)
                self.upsert_locations(conn, [record for _, record in validated.records])
                loaded_lines = {line for line, _ in validated.records}

            # Rows ignored as exact repeats were not loaded, so their row warnings don't apply.
            repeat_lines = {line for line, _ in validated.records} - loaded_lines
            issues = [
                issue for issue in issues
                if not (issue.severity == Severity.warning and issue.row_number in repeat_lines)
            ]
            issues.sort(key=lambda issue: (issue.row_number or 0))
            for issue in issues:
                self.add_issue(conn, upload_id, issue.row_number, issue.severity, issue.reason)
            warned_lines = {
                issue.row_number for issue in issues
                if issue.severity == Severity.warning and issue.row_number in loaded_lines
            }
            self.finish_upload(
                conn, upload_id,
                rows_loaded=len(loaded_lines),
                rows_ignored_as_repeats=ignored,
                rows_skipped=validated.rows_skipped,
                warnings=len(warned_lines),
            )
        return upload_id

    def _new_calls(
        self, conn: sqlite3.Connection, validated: ValidatedFile
    ) -> tuple[list[tuple[int, CallVersion]], int, list[UploadIssue]]:
        """Split validated calls into new rows and exact repeats, and find unknown references.

        Args:
            conn: Connection from transaction().
            validated: The checked calls file.

        Returns:
            (line number and call for each row to insert, number of repeats ignored,
            unknown campaign/location warnings for the rows to insert).
        """
        known_campaigns = {row[0] for row in conn.execute("SELECT campaign_id FROM campaigns")}
        known_locations = {row[0] for row in conn.execute("SELECT location_id FROM locations")}
        seen: set[tuple[str, str]] = set()
        to_insert: list[tuple[int, CallVersion]] = []
        warnings: list[UploadIssue] = []
        ignored = 0
        for line, call in validated.records:
            identity = (call.call_id, _ts(call.updated_at))
            if identity in seen or self.call_version_exists(conn, call.call_id, call.updated_at):
                ignored += 1
                continue
            seen.add(identity)
            to_insert.append((line, call))
            if call.campaign_id and call.campaign_id not in known_campaigns:
                warnings.append(UploadIssue(
                    row_number=line, severity=Severity.warning,
                    reason=(f"Campaign ID '{call.campaign_id}' is not in the loaded campaigns; "
                            "the call was loaded and shows as Unknown campaign until that "
                            "campaign is uploaded."),
                ))
            if call.location_id not in known_locations:
                warnings.append(UploadIssue(
                    row_number=line, severity=Severity.warning,
                    reason=(f"Location ID '{call.location_id}' is not in the loaded locations; "
                            "the call was loaded and shows as Unknown location until that "
                            "location is uploaded."),
                ))
        return to_insert, ignored, warnings

    def _conversation_warnings(
        self, conn: sqlite3.Connection, validated: ValidatedFile
    ) -> list[UploadIssue]:
        """Warn on conversations whose call is unknown or whose latest version was not answered.

        Args:
            conn: Connection from transaction().
            validated: The checked conversations file.

        Returns:
            One warning per affected row; the rows are still loaded.
        """
        latest_answered = {
            row[0]: bool(row[1])
            for row in conn.execute(
                "SELECT call_id, answered FROM call_versions AS cv WHERE updated_at = "
                "(SELECT MAX(updated_at) FROM call_versions WHERE call_id = cv.call_id)"
            )
        }
        warnings: list[UploadIssue] = []
        for line, conversation in validated.records:
            answered = latest_answered.get(conversation.call_id)
            if answered is None:
                reason = (f"Call ID '{conversation.call_id}' is not in the loaded calls; the "
                          "conversation was loaded and is used once that call is uploaded.")
            elif not answered:
                reason = (f"Call '{conversation.call_id}' was not answered; the conversation was "
                          "loaded but is not used, because only answered calls are scored.")
            else:
                continue
            warnings.append(UploadIssue(row_number=line, severity=Severity.warning, reason=reason))
        return warnings
