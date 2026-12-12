"""Request body decoding and JSON pieces shared by both modes."""

import json


class BadBody(ValueError):
    """The request body cannot be used. The message is safe to show to a child."""


def read_field(body, key, noun, missing):
    """Return (value, None), or (None, what is wrong with the body).

    Does not raise, so a handler can report a 409 ahead of a bad body.
    """
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return None, f"We couldn't read your {noun}. Please send it as JSON."
    if not isinstance(data, dict) or key not in data:
        return None, missing
    return data[key], None


def feedback_view(feedback):
    exact, partial = feedback
    return {"exact": exact, "partial": partial}


def history_view(history):
    return [{"guess": list(guess), "feedback": feedback_view(feedback)}
            for guess, feedback in history]
