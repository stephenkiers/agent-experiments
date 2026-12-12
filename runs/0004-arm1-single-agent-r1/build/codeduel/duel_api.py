"""Player, lobby and duel routes.

Secrets leave the server only through duel_view, and only for finished duels.
"""

from functools import wraps

from .duel import WAITING, Duel
from .game import InvalidGuess
from .payloads import feedback_view, history_view, read_field
from .players import InvalidName


class Unauthorized(Exception):
    pass


def signed_in(handler):
    """Require a known bearer token and pass the player to the handler."""
    @wraps(handler)
    def wrapper(state, request, *params):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        player = state.players.find(token.strip()) if scheme.lower() == "bearer" else None
        if player is None:
            raise Unauthorized("Tell us your name first.")
        return handler(state, request, player, *params)
    return wrapper


def duel_view(duel_id, duel):
    view = {
        "id": duel_id,
        "status": duel.status,
        "players": [{
            "playerId": seat.player_id,
            "name": seat.name,
            "secretSet": seat.secret is not None,
            "guesses": history_view(seat.guesses),
        } for seat in duel.seats],
        "turn": duel.turn,
        "winner": duel.winner,
        "draw": duel.draw,
        "maxGuesses": duel.max_guesses,
    }
    if duel.finished:
        view["secrets"] = {seat.player_id: seat.secret for seat in duel.seats}
    return view


def create_player(state, request):
    error = InvalidName('Send your name like this: {"name": "Sam"}.')
    player, token = state.players.register(read_field(request.body, "name", error))
    return 201, {"playerId": player.id, "token": token, "name": player.name}


@signed_in
def create_duel(state, request, player):
    duel_id = state.duels.add(Duel(player))
    with state.duels.open(duel_id) as duel:
        return 201, duel_view(duel_id, duel)


@signed_in
def lobby(state, request, player):
    with state.duels.all() as duels:
        return 200, {"duels": [
            {"id": duel_id,
             "host": {"playerId": duel.host.player_id, "name": duel.host.name}}
            for duel_id, duel in duels if duel.status == WAITING
        ]}


@signed_in
def get_duel(state, request, player, duel_id):
    with state.duels.open(duel_id) as duel:
        duel.seat(player.id)  # players only
        return 200, duel_view(duel_id, duel)


@signed_in
def join_duel(state, request, player, duel_id):
    with state.duels.open(duel_id) as duel:
        duel.join(player)
        return 200, duel_view(duel_id, duel)


@signed_in
def set_secret(state, request, player, duel_id):
    with state.duels.open(duel_id) as duel:
        duel.seat(player.id)
        # A locked secret answers 409 whatever the body holds.
        value = None
        if duel.status != WAITING and duel.seat(player.id).secret is None:
            value = read_field(request.body, "secret", InvalidGuess(
                'Send your code like this: {"secret": [4 colours]}.'))
        duel.set_secret(player.id, value)
        return 200, duel_view(duel_id, duel)


@signed_in
def make_guess(state, request, player, duel_id):
    with state.duels.open(duel_id) as duel:
        duel.check_turn(player.id)  # 403 or 409 before looking at the body
        value = read_field(request.body, "guess", InvalidGuess(
            'Send your guess like this: {"guess": [4 colours]}.'))
        feedback = duel.guess(player.id, value)
        return 200, {
            "feedback": feedback_view(feedback),
            "status": duel.status,
            "turn": duel.turn,
            "guessesLeft": duel.guesses_left(player.id),
        }


ROUTES = (
    ("POST", r"/players", create_player),
    ("GET", r"/lobby", lobby),
    ("POST", r"/duels", create_duel),
    ("GET", r"/duels/([^/]+)", get_duel),
    ("POST", r"/duels/([^/]+)/join", join_duel),
    ("POST", r"/duels/([^/]+)/secret", set_secret),
    ("POST", r"/duels/([^/]+)/guesses", make_guess),
)
