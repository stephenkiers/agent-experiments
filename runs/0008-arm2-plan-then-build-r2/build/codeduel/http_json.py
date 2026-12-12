"""JSON helpers shared by the API modules. No sockets here."""

import json
from dataclasses import dataclass


class BadRequest(Exception):
    """The request body cannot be understood."""


@dataclass(frozen=True)
class Request:
    """What a handler needs to know about one request."""

    stores: object
    body: bytes
    authorization: str = None


def parse_object(body):
    try:
        value = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        value = None
    if not isinstance(value, dict):
        raise BadRequest("We couldn't read that request.")
    return value


def error(code, message):
    return code, {"error": message}


def feedback_view(turn):
    return {"exact": turn.exact, "partial": turn.partial}
