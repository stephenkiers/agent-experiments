"""Routes and JSON shapes. No sockets or headers here."""

import json
import re

from .game import GameOver, InvalidGuess
from .registry import UnknownGame

_GAME_PATH = re.compile(r"/games/([^/]+)")
_GUESSES_PATH = re.compile(r"/games/([^/]+)/guesses")


def handle(registry, method: str, path: str, body: bytes) -> tuple:
    """Turn one request into (status, JSON-ready dict)."""
    path = path.partition("?")[0]
    try:
        if method == "GET" and path == "/health":
            return 200, {"status": "ok"}
        if method == "POST" and path == "/games":
            return 201, _game_payload(registry.create())
        match = _GUESSES_PATH.fullmatch(path)
        if method == "POST" and match:
            return 200, _guess(registry, match[1], body)
        match = _GAME_PATH.fullmatch(path)
        if method == "GET" and match:
            return 200, _game_payload(registry.get(match[1]))
    except UnknownGame as error:
        return 404, {"error": str(error)}
    except GameOver as error:
        return 409, {"error": str(error)}
    except InvalidGuess as error:
        return 400, {"error": str(error)}
    return 404, {"error": "There is nothing here."}


def _guess(registry, game_id, body) -> dict:
    # A bad body becomes None, so the registry still decides which error wins.
    value = read_field(body, "guess")
    feedback, state = registry.guess(game_id, value)
    return _with_secret(
        {
            "feedback": feedback_payload(feedback),
            "status": state.status,
            "guessesLeft": state.guesses_left,
        },
        state,
    )


def read_field(body: bytes, name: str):
    """One key of a JSON object body, or None if there is no such thing."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        return None
    return data.get(name) if isinstance(data, dict) else None


def _game_payload(state) -> dict:
    return _with_secret(
        {
            "id": state.id,
            "status": state.status,
            "maxGuesses": state.max_guesses,
            "guessesLeft": state.guesses_left,
            "guesses": [
                {
                    "guess": list(turn.guess),
                    "feedback": feedback_payload(turn.feedback),
                }
                for turn in state.turns
            ],
        },
        state,
    )


def feedback_payload(feedback) -> dict:
    return {"exact": feedback.exact, "partial": feedback.partial}


def _with_secret(payload, state) -> dict:
    if state.secret is not None:
        payload["secret"] = list(state.secret)
    return payload
