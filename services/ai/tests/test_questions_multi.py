"""Several questions in one message (spec 4 FR-302a).

One model call reads up to 3 questions; each gets its own checked reading and its own answer
from Analytics. The first question is the top-level result (as before); the others come in
`parts`, each with the question text it answers.
"""

import respx
from fakes import QueueModelClient, parsed_result
from test_questions import OPTIONS, _backends, _setup, ask, reading

from ai.questions import MAX_PARTS, PROMPT_VERSION, ModelReadings, build_system_prompt

TEXT = ("Which channel had the highest booking rate?\n"
        "How many calls did each channel get?\n"
        "What is the weather?")


def three() -> ModelReadings:
    """Two answerable questions and one out of scope."""
    return ModelReadings(questions=[
        reading(question="Which channel had the highest booking rate?", notes=[]),
        reading(question="How many calls did each channel get?", metric="calls", notes=[]),
        reading(question="What is the weather?", supported=False, reason="Not in the data."),
    ])


@respx.mock
def test_each_question_gets_its_own_answer(tmp_path) -> None:
    """One model call; the first question on top, the others in parts with their own answers."""
    route = _backends()
    model = QueueModelClient([parsed_result(three())])
    result = ask(tmp_path, model, question=TEXT)
    assert len(model.requests) == 1
    assert (result.status, result.question) == ("answered",
                                                "Which channel had the highest booking rate?")
    assert result.answer is not None
    assert [(p.question, p.status) for p in result.parts] == [
        ("How many calls did each channel get?", "answered"),
        ("What is the weather?", "unsupported")]
    assert result.parts[0].answer is not None and result.parts[0].structured["metric"] == "calls"
    assert result.parts[1].answer is None and "Not in the data." in result.parts[1].message
    assert route.call_count == 2  # the unsupported question sends nothing to Analytics
    assert result.parts[0].parts == []


@respx.mock
def test_more_than_three_questions_answers_the_first_three(tmp_path) -> None:
    """Questions past the third are not answered, and a note says so."""
    _backends()
    many = ModelReadings(questions=[reading(question=f"Q{i}?", notes=[]) for i in range(5)])
    result = ask(tmp_path, QueueModelClient([parsed_result(many)]), question="Q0? Q1? Q2? Q3? Q4?")
    assert 1 + len(result.parts) == MAX_PARTS == 3
    assert any("5 questions" in note and "first 3" in note for note in result.notes)


@respx.mock
def test_repeat_is_saved_and_recomputes_every_answer(tmp_path) -> None:
    """A repeat makes no model call and costs nothing, but every answer is worked out again."""
    route = _backends()
    setup = _setup(tmp_path)
    model = QueueModelClient([parsed_result(three())])
    ask(tmp_path, model, question=TEXT, setup=setup)
    again = ask(tmp_path, model, question=TEXT, setup=setup)
    assert again.cached is True and again.cost_usd == 0.0
    assert len(model.requests) == 1
    assert [p.question for p in again.parts] == ["How many calls did each channel get?",
                                                 "What is the weather?"]
    assert again.answer is not None and again.parts[0].answer is not None
    assert route.call_count == 4


@respx.mock
def test_single_question_has_no_parts(tmp_path) -> None:
    """One question: same result as before, with the question text and no parts."""
    _backends()
    only = ModelReadings(questions=[reading(question="Which channel is best?")])
    result = ask(tmp_path, QueueModelClient([parsed_result(only)]))
    assert result.parts == [] and result.question == "Which channel is best?"


@respx.mock
def test_reading_saved_by_an_older_prompt_is_read_again(tmp_path) -> None:
    """A saved reading without this prompt version is treated as not saved."""
    _backends()
    settings, store, budget = setup = _setup(tmp_path)
    store.save_reading("Which channel is best?", "latest", 7,
                       {"status": "answered", "structured": None, "notes": ["old"]})
    model = QueueModelClient([parsed_result(ModelReadings(questions=[reading()]))])
    result = ask(tmp_path, model, setup=setup)
    assert len(model.requests) == 1 and result.cached is False
    assert store.get_reading("Which channel is best?", "latest", 7)["prompt_version"] == \
        PROMPT_VERSION


def test_prompt_explains_several_questions() -> None:
    """The system prompt tells the model to return one entry per question, up to 3."""
    prompt = build_system_prompt(OPTIONS)
    assert "up to 3" in prompt and "one entry per question" in prompt
    assert PROMPT_VERSION == "question-v2"


@respx.mock
def test_all_unreadable_is_not_saved(tmp_path) -> None:
    """An empty list of readings is unreadable and not saved."""
    _backends()
    settings, store, budget = setup = _setup(tmp_path)
    result = ask(tmp_path, QueueModelClient([parsed_result(ModelReadings(questions=[]))]),
                 setup=setup)
    assert result.status == "unreadable"
    assert store.get_reading("Which channel is best?", "latest", 7) is None
