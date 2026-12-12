"""Routes and response shapes for players and duels. No sockets here."""

from codeduel import players, rules
from codeduel.apiutil import (
    BadRequest, authenticate, error, feedback, read_field, turns)
from codeduel.duel import FINISHED, DuelConflict


def handle(app, method, parts, body: bytes, authorization):
    """Answer as (status_code, dict), or None if the route is not handled here."""
    if method == "POST" and parts == ["players"]:
        return _register(app, body)

    # Match the route before the token, so that unknown routes are always 404.
    duel_id = None
    if method == "POST" and parts == ["duels"]:
        action = _open
    elif method == "GET" and parts == ["lobby"]:
        action = _lobby
    elif len(parts) >= 2 and parts[0] == "duels" and parts[1]:
        duel_id = parts[1]
        action = _DUEL_ROUTES.get((method, tuple(parts[2:])))
        if action is None:
            return None
    else:
        return None

    player = authenticate(app.players, authorization)
    if player is None:
        return error(401, "missing or unknown token")
    if duel_id is None:
        return action(app, player)
    duel = app.duels.get(duel_id)
    if duel is None:
        return error(404, "duel not found")
    if action is not _join and not duel.has_player(player.id):
        return error(403, "you are not a player in this duel")
    try:
        return action(duel, player, body)
    except (BadRequest, rules.InvalidGuess) as invalid:
        return error(400, str(invalid))
    except DuelConflict as conflict:
        return error(409, str(conflict))


def _register(app, body):
    try:
        name = players.parse_name(read_field(body, "name"))
    except (BadRequest, players.InvalidName) as invalid:
        return error(400, str(invalid))
    player, token = app.players.register(name)
    return 201, {"playerId": player.id, "token": token, "name": player.name}


def _open(app, player):
    return 201, _duel_state(app.duels.create(player).snapshot())


def _lobby(app, player):
    duels = []
    for snapshot in app.duels.waiting():
        host = snapshot.players[0]
        duels.append({"id": snapshot.id,
                      "host": {"playerId": host.id, "name": host.name}})
    return 200, {"duels": duels}


def _get(duel, player, body):
    return 200, _duel_state(duel.snapshot())


def _join(duel, player, body):
    return 200, _duel_state(duel.join(player))


def _set_secret(duel, player, body):
    code = rules.parse_guess(read_field(body, "secret"), noun="secret")
    return 200, _duel_state(duel.set_secret(player.id, code))


def _guess(duel, player, body):
    colours = rules.parse_guess(read_field(body, "guess"))
    snapshot = duel.guess(player.id, colours)
    return 200, {
        "feedback": feedback(snapshot.player(player.id).turns[-1].feedback),
        "status": snapshot.status,
        "turn": snapshot.turn,
        "guessesLeft": snapshot.guesses_left(player.id),
    }


# Routes below /duels/{id}: (method, remaining path parts) to action.
_DUEL_ROUTES = {
    ("GET", ()): _get,
    ("POST", ("join",)): _join,
    ("POST", ("secret",)): _set_secret,
    ("POST", ("guesses",)): _guess,
}


def _duel_state(snapshot):
    state = {
        "id": snapshot.id,
        "status": snapshot.status,
        "players": [
            {"playerId": view.id, "name": view.name,
             "secretSet": view.secret_set, "guesses": turns(view.turns)}
            for view in snapshot.players
        ],
        "turn": snapshot.turn,
        "winner": snapshot.winner,
        "draw": snapshot.draw,
        "maxGuesses": snapshot.max_guesses,
    }
    if snapshot.status == FINISHED:
        state["secrets"] = {view.id: list(view.secret) for view in snapshot.players}
    return state
