"""Routes, request checks and JSON shapes. No sockets here."""

import re

from . import duel_api
from .game import IN_PROGRESS, GameFinished
from .http_json import BadRequest, Request, error, feedback_view, parse_object
from .duel import DuelConflict, NotAPlayer
from .player import InvalidName
from .rules import InvalidGuess
from .store import Unauthorized, UnknownDuel, UnknownGame


def handle(stores, method, path, body, authorization=None):
    """Answer one request. Returns (status code, JSON-ready dict)."""
    path = path.split("?", 1)[0]
    for pattern, allowed_method, action in ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        if method != allowed_method:
            return error(405, "You can't do that here.")
        try:
            return action(Request(stores, body, authorization), *match.groups())
        except Unauthorized:
            return error(401, "Please pick a name first.")
        except UnknownDuel:
            return error(404, "We can't find that duel.")
        except NotAPlayer:
            return error(403, "You are not playing in this duel.")
        except DuelConflict as problem:
            return error(409, str(problem))
        except UnknownGame:
            return error(404, "We can't find that game.")
        except GameFinished:
            return error(409, "This game is over. Start a new one!")
        except (BadRequest, InvalidGuess, InvalidName) as problem:
            return error(400, str(problem))
    return error(404, "There is nothing here.")


def health(request):
    return 200, {"status": "ok"}


def create_game(request):
    if request.body:
        parse_object(request.body)
    return 201, game_view(request.stores.games.create().state())


def make_guess(request, game_id):
    game = request.stores.games.get(game_id)
    data = parse_object(request.body)
    state = game.make_guess(data.get("guess"))
    response = {
        "feedback": feedback_view(state.guesses[-1]),
        "status": state.status,
        "guessesLeft": state.guesses_left,
    }
    return 200, reveal_if_finished(response, state)


def show_game(request, game_id):
    state = request.stores.games.get(game_id).state()
    return 200, reveal_if_finished(game_view(state), state)


def game_view(state):
    return {
        "id": state.id,
        "status": state.status,
        "maxGuesses": state.max_guesses,
        "guessesLeft": state.guesses_left,
        "guesses": [
            {"guess": list(turn.guess), "feedback": feedback_view(turn)}
            for turn in state.guesses
        ],
    }


def reveal_if_finished(response, state):
    """The one place that decides when the secret is shown."""
    if state.status != IN_PROGRESS:
        response["secret"] = list(state.secret)
    return response


ROUTES = (
    (re.compile(r"/health"), "GET", health),
    (re.compile(r"/games"), "POST", create_game),
    (re.compile(r"/games/([^/]+)"), "GET", show_game),
    (re.compile(r"/games/([^/]+)/guesses"), "POST", make_guess),
) + duel_api.ROUTES
