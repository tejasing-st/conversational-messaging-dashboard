"""Ready-made questions for the Ask a question page (spec 4 FR-306a).

Served in QueryOptions so the UI only renders them (Constitution II). Each question uses only
metrics, groupings and filters in the allowed list and names no campaign, agent or location, so
it works on any uploaded data. Spend is never split by agent or outcome, because spend is
recorded per campaign. Picking one sends it to the AI reader like a typed question.
"""

from analytics.query_models import QuestionGroup

# Most one-click question buttons shown at once.
MAX_QUICK = 6

# Extra one-click questions shown after the examples.
QUICK_EXTRAS = [
    "Which campaign has the highest return on spend?",
    "Which agent has the highest booking rate?",
    "How did the booking rate change week by week?",
]

# Every ready-made question, grouped by topic, for the "Browse questions" list.
QUESTION_GROUPS: list[QuestionGroup] = [
    QuestionGroup(topic="Calls and answering", questions=[
        "How many calls did we get in total?",
        "How many calls did each channel bring in?",
        "Which location got the most calls?",
        "How many calls came in each day?",
        "What is the answer rate for each location?",
        "Which channel has the lowest answer rate?",
        "How many calls were missed at each location?",
        "How many calls went to voicemail each week?",
    ]),
    QuestionGroup(topic="Bookings and leads", questions=[
        "Which channel had the highest booking rate?",
        "What is the booking rate for each campaign?",
        "Which location has the highest booking rate?",
        "What is the lead rate for each channel?",
        "How many calls from each location were not qualified last month?",
        "Which campaign has the highest not qualified share?",
        "How many booked calls came in each week?",
    ]),
    QuestionGroup(topic="Revenue", questions=[
        "What was the total revenue?",
        "Which campaign brought in the most revenue?",
        "What is the revenue per call for each channel?",
        "What is the average booking value at each location?",
        "How did revenue change week by week?",
    ]),
    QuestionGroup(topic="Spend and return", questions=[
        "How much did we spend on each campaign?",
        "What was the cost per lead for each campaign?",
        "Which campaign has the lowest cost per booking?",
        "What is the cost per call for each channel?",
        "Which campaign has the highest return on spend?",
        "What is the return on spend for each channel?",
    ]),
    QuestionGroup(topic="Agents", questions=[
        "Which agent has the highest booking rate?",
        "Which agent has the lowest booking rate?",
        "How many calls did each agent answer?",
        "What is the average call length for each agent?",
        "How do human and AI agents compare on booking rate?",
        "How do human and AI agents compare on lead rate?",
    ]),
    QuestionGroup(topic="Call quality", questions=[
        "Which agents have the highest share of Good calls?",
        "Which agents have the highest Poor share?",
        "What share of calls were scored Good for each campaign?",
        "Which location has the highest Poor share?",
        "What share of calls have no conversation data, by channel?",
        "What is the average call length for each outcome?",
    ]),
    QuestionGroup(topic="Trends", questions=[
        "How did the booking rate change week by week?",
        "What was the answer rate each day?",
        "How many calls came in each week?",
        "How did the cost per lead change week by week?",
    ]),
]


def quick_questions(examples: list[str]) -> list[str]:
    """Return the one-click questions: the examples first, then the extras, without repeats.

    Args:
        examples: The example questions (also used in the "can't answer that yet" reply).

    Returns:
        Up to MAX_QUICK questions.
    """
    return list(dict.fromkeys([*examples, *QUICK_EXTRAS]))[:MAX_QUICK]
