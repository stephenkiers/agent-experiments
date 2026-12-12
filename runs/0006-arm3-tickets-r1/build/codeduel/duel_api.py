"""Duel routes, the bearer token and JSON shapes. No sockets or game rules here."""

import re

from .api import feedback_payload, read_field
from .duel import NotAllowed, NotInDuel
from .duel_registry import UnknownDuel
from .game import InvalidGuess
from .players import InvalidName

_ROUTES = (
    ("POST", re.compile(r"/players"), "create_player"),
    ("POST", re.compile(r"/duels"), "create"),
    ("GET", re.compile(r"/lobby"), "lobby"),
    ("GET", re.compile(r"/duels/([^/]+)"), "get"),
    ("POST", re.compile(r"/duels/([^/]+)/join"), "join"),
    ("POST", re.compile(r"/duels/([^/]+)/secret"), "secret"),
    ("POST", re.compile(r"/duels/([^/]+)/guesses"), "guess"),
)

_STATUS_CODES = {
    UnknownDuel: 404,
    NotInDuel: 403,
    NotAllowed: 409,
    InvalidGuess: 400,
    InvalidName: 400,
}


def handle(players, duels, method, path, body, authorization):
    """Return (status, JSON-ready dict), or None if this is not a duel route."""
    path = path.partition("?")[0]
    for route_method, pattern, action in _ROUTES:
        match = pattern.fullmatch(path)
        if method == route_method and match:
            break
    else:
        return None

    try:
        if action == "create_player":
            player, token = players.create(read_field(body, "name"))
            return 201, {"playerId": player.id, "token": token, "name": player.name}

        player = _authenticate(players, authorization)
        if player is None:
            return 401, {"error": "Pick a name first, then try again."}

        if action == "create":
            return 201, _duel_payload(duels.create(player))
        if action == "lobby":
            return 200, {
                "duels": [
                    {"id": duel_id, "host": _player_payload(host)}
                    for duel_id, host in duels.lobby()
                ]
            }

        duel_id = match[1]
        if action == "get":
            return 200, _duel_payload(duels.get(duel_id, player))
        if action == "join":
            return 200, _duel_payload(duels.join(duel_id, player))
        # A bad body becomes None, so the registry decides which error wins.
        if action == "secret":
            value = read_field(body, "secret")
            return 200, _duel_payload(duels.set_secret(duel_id, player, value))
        feedback, state = duels.guess(duel_id, player, read_field(body, "guess"))
        return 200, _guess_payload(player, feedback, state)
    except tuple(_STATUS_CODES) as error:
        return _STATUS_CODES[type(error)], {"error": str(error)}


def _authenticate(players, authorization):
    """The Player for an "Authorization: Bearer <token>" value, or None."""
    parts = (authorization or "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return players.authenticate(parts[1])


def _player_payload(player) -> dict:
    return {"playerId": player.id, "name": player.name}


def _guess_payload(player, feedback, state) -> dict:
    own = next(p for p in state.players if p.player.id == player.id)
    return {
        "feedback": feedback_payload(feedback),
        "status": state.status,
        "turn": state.turn,
        "guessesLeft": own.guesses_left,
    }


def _duel_payload(state) -> dict:
    payload = {
        "id": state.id,
        "status": state.status,
        "players": [
            {
                **_player_payload(p.player),
                "secretSet": p.secret_set,
                "guesses": [
                    {
                        "guess": list(turn.guess),
                        "feedback": feedback_payload(turn.feedback),
                    }
                    for turn in p.turns
                ],
            }
            for p in state.players
        ],
        "turn": state.turn,
        "winner": state.winner,
        "draw": state.draw,
        "maxGuesses": state.max_guesses,
    }
    if state.secrets is not None:
        payload["secrets"] = {
            player_id: list(code) for player_id, code in state.secrets.items()
        }
    return payload
