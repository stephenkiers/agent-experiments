"""Duel routes, authentication, response shapes and status codes."""

import re

from .duel import DuelConflict
from .duel_store import DuelNotFound
from .payloads import error, feedback, read_field
from .players import InvalidName
from .rules import InvalidGuess

# (method, path pattern, action). Every action but "register" needs a token.
ROUTES = (
    ("POST", re.compile(r"/players"), "register"),
    ("POST", re.compile(r"/duels"), "create"),
    ("GET", re.compile(r"/lobby"), "lobby"),
    ("GET", re.compile(r"/duels/([^/]+)"), "state"),
    ("POST", re.compile(r"/duels/([^/]+)/join"), "join"),
    ("POST", re.compile(r"/duels/([^/]+)/secret"), "secret"),
    ("POST", re.compile(r"/duels/([^/]+)/guesses"), "guess"),
)


def handle(players, duels, method: str, path: str, body: bytes,
           authorization=None):
    """Answer with (status code, dict), or None if this is not a duel route."""
    path = path.split("?", 1)[0]
    for route_method, pattern, action in ROUTES:
        match = pattern.fullmatch(path)
        if method == route_method and match:
            break
    else:
        return None

    try:
        if action == "register":
            player, token = players.register(read_field(body, "name"))
            return 201, {"playerId": player.id, "token": token,
                         "name": player.name}

        caller = _authenticate(players, authorization)
        if caller is None:
            return error(401, "Please pick a name to play.")

        if action == "create":
            with duels.open(duels.create(caller)) as duel:
                return 201, _duel_state(duel)
        if action == "lobby":
            return 200, {"duels": [
                {"id": duel_id, "host": _player(host)}
                for duel_id, host in duels.waiting()
            ]}

        # Responses are built inside the block so that they are consistent.
        with duels.open(match.group(1)) as duel:
            if action == "join":
                duel.join(caller)
                return 200, _duel_state(duel)
            if not duel.has_player(caller.id):
                return error(403, "You're not playing in this duel.")
            if action == "secret":
                duel.set_secret(caller.id, read_field(body, "secret"))
            elif action == "guess":
                turn = duel.guess(caller.id, read_field(body, "guess"))
                return 200, _guess_result(duel, caller, turn)
            return 200, _duel_state(duel)
    except DuelNotFound:
        return error(404, "We can't find that duel.")
    except DuelConflict as exc:
        return error(409, str(exc))
    except (InvalidName, InvalidGuess) as exc:
        return error(400, str(exc))


def _authenticate(players, authorization):
    """The player named by a "Bearer <token>" header, or None."""
    parts = (authorization or "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return players.find(parts[1])


def _player(player) -> dict:
    return {"playerId": player.id, "name": player.name}


def _duel_state(duel) -> dict:
    state = {
        "id": duel.id,
        "status": duel.status,
        "players": [
            {
                **_player(player),
                "secretSet": duel.secret_of(player.id) is not None,
                "guesses": [
                    {"guess": list(turn.guess),
                     "feedback": feedback(turn.feedback)}
                    for turn in duel.turns_of(player.id)
                ],
            }
            for player in duel.players
        ],
        "turn": duel.turn,
        "winner": duel.winner,
        "draw": duel.draw,
        "maxGuesses": duel.max_guesses,
    }
    # Secrets are never revealed before the duel is finished.
    if duel.status == "finished":
        state["secrets"] = {
            player.id: list(duel.secret_of(player.id))
            for player in duel.players
        }
    return state


def _guess_result(duel, caller, turn) -> dict:
    return {
        "feedback": feedback(turn.feedback),
        "status": duel.status,
        "turn": duel.turn,
        "guessesLeft": duel.guesses_left(caller.id),
    }
