"""Tests for conversations file validation (spec 3 T006).

Rules: specs/003 data-model.md Conversation.call_id, Conversation.steps,
Conversation.objection_raised, Conversation.transcript; spec FR-201, FR-202.
"""

import pytest

from ingestion.models import FileType, Severity, Step
from ingestion.validation import FileRejected, validate_conversation_row, validate_file

ROW = {
    "call_id": "c_1",
    "steps": "greeting|identify_need|qualify|offer_booking",
    "objection_raised": "false",
    "transcript": "Agent: Hello...",
}
HEADER = b"call_id,steps,objection_raised,transcript\n"


def test_valid_row_becomes_conversation() -> None:
    """Steps are split on '|' in order, the flag is read, and the transcript is kept."""
    result = validate_conversation_row(2, ROW)
    assert result.skip_reason is None
    assert result.record.steps == [Step.greeting, Step.identify_need, Step.qualify,
                                   Step.offer_booking]
    assert result.record.objection_raised is False
    assert result.record.transcript == "Agent: Hello..."


def test_steps_and_flag_ignore_case_and_spaces() -> None:
    """Allowed values match regardless of letter case; spaces around '|' are ignored."""
    row = {**ROW, "steps": "Greeting | HANDLE_OBJECTION", "objection_raised": "TRUE"}
    result = validate_conversation_row(2, row)
    assert result.record.steps == [Step.greeting, Step.handle_objection]
    assert result.record.objection_raised is True


def test_empty_transcript_is_allowed() -> None:
    """Conversation.transcript may be empty."""
    result = validate_conversation_row(2, {**ROW, "transcript": ""})
    assert result.record is not None
    assert result.record.transcript == ""


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("call_id", ""),
        ("steps", ""),
        ("steps", "greeting|small_talk"),
        ("steps", "greeting||qualify"),
        ("objection_raised", "maybe"),
        ("objection_raised", ""),
    ],
)
def test_invalid_rows_are_skipped_naming_the_field(field, value) -> None:
    """Missing call_id, empty or unknown steps, and a bad flag skip the row."""
    result = validate_conversation_row(5, {**ROW, field: value})
    assert result.record is None
    assert field in result.skip_reason


def test_unknown_step_is_named_in_reason() -> None:
    """The reason names the step that is not allowed."""
    result = validate_conversation_row(5, {**ROW, "steps": "greeting|small_talk"})
    assert "small_talk" in result.skip_reason


def test_missing_column_rejects_file() -> None:
    """A file without a required column is rejected whole."""
    with pytest.raises(FileRejected) as error:
        validate_file(b"call_id,steps,transcript\nc_1,greeting,hi\n", FileType.conversations)
    assert error.value.details == {"missing_columns": ["objection_raised"]}


def test_repeated_call_id_last_row_wins_with_warning() -> None:
    """Both rows are kept in file order (last stored) and the later one is warned about."""
    content = HEADER + b"c_1,greeting,false,first\nc_1,greeting|qualify,true,second\n"
    validated = validate_file(content, FileType.conversations)
    assert [r.transcript for _, r in validated.records] == ["first", "second"]
    warnings = [i for i in validated.issues if i.severity == Severity.warning]
    assert [(w.row_number, "c_1" in w.reason) for w in warnings] == [(3, True)]


def test_skipped_row_reports_line_number() -> None:
    """A skipped row is listed with its spreadsheet line number."""
    content = HEADER + b"c_1,greeting,false,ok\nc_2,bogus,false,bad\n"
    validated = validate_file(content, FileType.conversations)
    assert validated.rows_skipped == 1
    skipped = [i for i in validated.issues if i.severity == Severity.skipped]
    assert skipped[0].row_number == 3
