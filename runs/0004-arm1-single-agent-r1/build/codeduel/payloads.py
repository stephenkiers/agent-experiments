"""Reading request bodies and shaping the JSON that practice and duels share."""

import json


def read_field(body, field, error):
    """Return body[field] from a JSON object, or raise the given error."""
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict) or field not in data:
        raise error
    return data[field]


def feedback_view(feedback):
    exact, partial = feedback
    return {"exact": exact, "partial": partial}


def history_view(guesses):
    return [{"guess": code, "feedback": feedback_view(feedback)}
            for code, feedback in guesses]
