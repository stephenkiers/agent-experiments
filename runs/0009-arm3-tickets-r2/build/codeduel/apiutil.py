"""Helpers shared by the route modules: errors, bodies, JSON shapes, tokens."""

import json
from typing import Optional

from codeduel.players import Player


class BadRequest(ValueError):
    """A request body that cannot be read. The message is fit to return to a client."""


def error(status, message) -> tuple:
    return status, {"error": message}


def feedback(value) -> dict:
    return {"exact": value.exact, "partial": value.partial}


def turns(items) -> list:
    return [
        {"guess": list(turn.guess), "feedback": feedback(turn.feedback)}
        for turn in items
    ]


def read_field(body: bytes, key: str):
    """Return the value of key in a JSON object body, or raise BadRequest."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise BadRequest("body must be JSON") from None
    if not isinstance(data, dict) or key not in data:
        raise BadRequest(f"body must be an object with a {key}")
    return data[key]


def authenticate(players, authorization) -> Optional[Player]:
    """Return the player named by an Authorization header value, or None."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer":
        return None
    return players.by_token(token.strip())
