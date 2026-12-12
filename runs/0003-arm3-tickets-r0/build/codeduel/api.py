"""Routes, request decoding, response shapes and status codes."""

import re

from .game import GameFinished
from .payloads import error, feedback, read_field
from .rules import InvalidGuess
from .store import GameNotFound

GAME_PATH = re.compile(r"/games/([^/]+)")
GUESS_PATH = re.compile(r"/games/([^/]+)/guesses")


def handle(store, method: str, path: str, body: bytes) -> tuple:
    """Answer one request with (status code, dict payload)."""
    path = path.split("?", 1)[0]
    try:
        if method == "GET" and path == "/health":
            return 200, {"status": "ok"}

        if method == "POST" and path == "/games":
            game_id = store.create().id
            with store.open(game_id) as game:
                return 201, _game_state(game)

        match = GAME_PATH.fullmatch(path)
        if method == "GET" and match:
            with store.open(match.group(1)) as game:
                return 200, _game_state(game)

        match = GUESS_PATH.fullmatch(path)
        if method == "POST" and match:
            with store.open(match.group(1)) as game:
                turn = game.submit(read_field(body, "guess"))
                return 200, _guess_result(game, turn)
    except GameNotFound:
        return error(404, "We can't find that game.")
    except GameFinished:
        return error(409, "This game is over. Start a new game to play again.")
    except InvalidGuess as exc:
        return error(400, str(exc))

    return error(404, "We can't find that page.")


def _game_state(game) -> dict:
    return _with_secret(game, {
        "id": game.id,
        "status": game.status,
        "maxGuesses": game.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": [
            {"guess": list(turn.guess), "feedback": feedback(turn.feedback)}
            for turn in game.turns
        ],
    })


def _guess_result(game, turn) -> dict:
    return _with_secret(game, {
        "feedback": feedback(turn.feedback),
        "status": game.status,
        "guessesLeft": game.guesses_left,
    })


def _with_secret(game, payload: dict) -> dict:
    """Add the secret, but only once the game is finished."""
    if game.finished:
        payload["secret"] = list(game.secret)
    return payload
