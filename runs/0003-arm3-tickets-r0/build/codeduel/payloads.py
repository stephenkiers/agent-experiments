"""JSON helpers shared by the practice and duel APIs."""

import json


def error(status: int, message: str) -> tuple:
    return status, {"error": message}


def feedback(feedback) -> dict:
    return {"exact": feedback.exact, "partial": feedback.partial}


def read_field(body: bytes, name: str) -> object:
    """That field of the JSON body, or None if there is none to read."""
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return None
    return data.get(name) if isinstance(data, dict) else None
