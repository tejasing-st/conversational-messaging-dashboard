"""Tests for agents file validation (spec 3 T007).

Rules: specs/003 data-model.md Agent.agent_id, Agent.name, Agent.type; spec FR-203.
"""

import pytest

from ingestion.models import AgentType, FileType, Severity
from ingestion.validation import FileRejected, validate_agent_row, validate_file

ROW = {"agent_id": "agt_01", "name": "Avery Brooks", "type": "human"}


def test_valid_row_becomes_agent() -> None:
    """A valid agents row becomes an Agent."""
    result = validate_agent_row(2, ROW)
    assert result.record.agent_id == "agt_01"
    assert result.record.name == "Avery Brooks"
    assert result.record.type == AgentType.human


def test_type_ignores_case() -> None:
    """Agent.type matches regardless of letter case."""
    assert validate_agent_row(2, {**ROW, "type": "AI"}).record.type == AgentType.ai


def test_empty_name_is_allowed() -> None:
    """Agent.name may be empty (the agent_id is shown instead)."""
    result = validate_agent_row(2, {**ROW, "name": ""})
    assert result.record is not None
    assert result.record.name is None


@pytest.mark.parametrize(("field", "value"), [("agent_id", ""), ("type", "robot"), ("type", "")])
def test_invalid_rows_are_skipped(field, value) -> None:
    """Missing agent_id or a type other than human/ai skips the row and names the field."""
    result = validate_agent_row(4, {**ROW, field: value})
    assert result.record is None
    assert field in result.skip_reason


def test_missing_column_rejects_file() -> None:
    """A file without the type column is rejected whole."""
    with pytest.raises(FileRejected) as error:
        validate_file(b"agent_id,name\nagt_01,A\n", FileType.agents)
    assert error.value.details == {"missing_columns": ["type"]}


def test_repeated_agent_id_last_row_wins_with_warning() -> None:
    """A repeated agent_id is warned about on the later row."""
    content = b"agent_id,name,type\nagt_01,A,human\nagt_01,B,ai\n"
    validated = validate_file(content, FileType.agents)
    assert [r.name for _, r in validated.records] == ["A", "B"]
    warnings = [i for i in validated.issues if i.severity == Severity.warning]
    assert [w.row_number for w in warnings] == [3]
