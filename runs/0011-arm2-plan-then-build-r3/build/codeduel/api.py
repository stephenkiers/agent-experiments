"""Routes, authentication and errors to statuses. Opens no sockets."""

import re

from . import duel_api, practice_api
from .duel import Conflict, NotInDuel
from .game import GameFinished
from .payloads import BadBody
from .players import InvalidName
from .rules import InvalidGuess
from .store import UnknownDuel, UnknownGame


def error(status, message):
    return status, {"error": message}


def handle(state, method, path, body, authorization=None):
    """Answer one request with (status, payload)."""
    path = path.split("?", 1)[0]
    for pattern, allowed_method, action, needs_player in _ROUTES:
        match = pattern.fullmatch(path)
        if match:
            if method != allowed_method:
                return error(405, "You can't do that here.")
            args = [state]
            if needs_player:
                player = _authenticate(state, authorization)
                if player is None:
                    return error(401, "Please pick a name first.")
                args.append(player)
            try:
                return action(*args, body, *match.groups())
            except UnknownGame:
                return error(404, "We can't find that game.")
            except UnknownDuel:
                return error(404, "We can't find that duel.")
            except NotInDuel:
                return error(403, "This isn't your duel.")
            except GameFinished:
                return error(409, "This game is already over.")
            except Conflict as conflict:
                return error(409, str(conflict))
            except (InvalidGuess, InvalidName, BadBody) as invalid:
                return error(400, str(invalid))
    return error(404, "There is nothing here.")


def _authenticate(state, authorization):
    """The player named by "Bearer <token>", or None."""
    parts = (authorization or "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return state.players.by_token(parts[1])


def _route(pattern, method, action, needs_player=True):
    return re.compile(pattern), method, action, needs_player


_ROUTES = (
    _route(r"/health", "GET", practice_api.health, False),
    _route(r"/games", "POST", practice_api.create_game, False),
    _route(r"/games/([^/]+)", "GET", practice_api.read_game, False),
    _route(r"/games/([^/]+)/guesses", "POST", practice_api.make_guess, False),
    _route(r"/players", "POST", duel_api.create_player, False),
    _route(r"/duels", "POST", duel_api.create_duel),
    _route(r"/lobby", "GET", duel_api.lobby),
    _route(r"/duels/([^/]+)", "GET", duel_api.read_duel),
    _route(r"/duels/([^/]+)/join", "POST", duel_api.join),
    _route(r"/duels/([^/]+)/secret", "POST", duel_api.set_secret),
    _route(r"/duels/([^/]+)/guesses", "POST", duel_api.make_guess),
)
