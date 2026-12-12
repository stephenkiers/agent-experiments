"""Request and response helpers shared by the practice and duel endpoints."""

import json


class BadRequest(ValueError):
    """The request body cannot be understood."""


def error(status, message):
    return status, {"error": message}


def read_field(body, name, kind):
    """Return one field of a JSON object body. `kind` only words the error."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise BadRequest("the body must be JSON") from None
    if not isinstance(data, dict) or name not in data:
        raise BadRequest(f'the body must be an object with a "{name}" {kind}')
    return data[name]


def feedback_view(record):
    return {"exact": record.exact, "partial": record.partial}
