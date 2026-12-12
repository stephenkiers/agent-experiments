"""Player, lobby and duel requests, and their JSON shapes."""

import re

from .duel import FINISHED
from .http_json import feedback_view, parse_object
from .store import Unauthorized


def authenticate(request):
    parts = (request.authorization or "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise Unauthorized()
    return request.stores.players.by_token(parts[1])


def find_duel(request, duel_id):
    """Return (caller, duel) for a request only the duel's players may make."""
    player = authenticate(request)
    duel = request.stores.duels.get(duel_id)
    duel.check_player(player.id)
    return player, duel


def create_player(request):
    data = parse_object(request.body)
    player, token = request.stores.players.register(data.get("name"))
    return 201, {"playerId": player.id, "token": token, "name": player.name}


def create_duel(request):
    player = authenticate(request)
    if request.body:
        parse_object(request.body)
    return 201, duel_view(request.stores.duels.create(player).state())


def show_lobby(request):
    authenticate(request)
    duels = []
    for state in request.stores.duels.waiting():
        host = state.players[0]
        duels.append({"id": state.id, "host": {"playerId": host.id, "name": host.name}})
    return 200, {"duels": duels}


def join_duel(request, duel_id):
    player = authenticate(request)
    duel = request.stores.duels.get(duel_id)
    if request.body:
        parse_object(request.body)
    return 200, duel_view(duel.join(player))


def set_secret(request, duel_id):
    player, duel = find_duel(request, duel_id)
    data = parse_object(request.body)
    return 200, duel_view(duel.set_secret(player.id, data.get("secret")))


def make_guess(request, duel_id):
    player, duel = find_duel(request, duel_id)
    data = parse_object(request.body)
    state = duel.make_guess(player.id, data.get("guess"))
    guesses = state.player(player.id).guesses
    return 200, {
        "feedback": feedback_view(guesses[-1]),
        "status": state.status,
        "turn": state.turn,
        "guessesLeft": state.max_guesses - len(guesses),
    }


def show_duel(request, duel_id):
    _, duel = find_duel(request, duel_id)
    return 200, duel_view(duel.state())


def duel_view(state):
    """The duel as players see it, and the one place that reveals secrets."""
    view = {
        "id": state.id,
        "status": state.status,
        "players": [
            {
                "playerId": player.id,
                "name": player.name,
                "secretSet": player.secret is not None,
                "guesses": [
                    {"guess": list(turn.guess), "feedback": feedback_view(turn)}
                    for turn in player.guesses
                ],
            }
            for player in state.players
        ],
        "turn": state.turn,
        "winner": state.winner,
        "draw": state.draw,
        "maxGuesses": state.max_guesses,
    }
    if state.status == FINISHED:
        view["secrets"] = {player.id: list(player.secret) for player in state.players}
    return view


ROUTES = (
    (re.compile(r"/players"), "POST", create_player),
    (re.compile(r"/lobby"), "GET", show_lobby),
    (re.compile(r"/duels"), "POST", create_duel),
    (re.compile(r"/duels/([^/]+)"), "GET", show_duel),
    (re.compile(r"/duels/([^/]+)/join"), "POST", join_duel),
    (re.compile(r"/duels/([^/]+)/secret"), "POST", set_secret),
    (re.compile(r"/duels/([^/]+)/guesses"), "POST", make_guess),
)
