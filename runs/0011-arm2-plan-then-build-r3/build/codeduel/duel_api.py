"""Handlers for players, the lobby and duels."""

from .duel import FINISHED
from .payloads import BadBody, feedback_view, history_view, read_field
from .players import parse_name


def create_player(state, body):
    raw, problem = read_field(body, "name", "name",
                              'Please send your name as "name".')
    if problem:
        raise BadBody(problem)
    player = state.players.create(parse_name(raw))
    # The only response that carries a token.
    return 201, {"playerId": player.id, "token": player.token, "name": player.name}


def create_duel(state, player, body):
    duel = state.duels.create(player)
    # Locked: the lobby already lists it, so someone may be joining.
    with state.duels.locked(duel.id) as duel:
        return 201, _duel_view(duel)


def lobby(state, player, body):
    return 200, {"duels": [
        {"id": duel_id, "host": {"playerId": host.id, "name": host.name}}
        for duel_id, host in state.duels.waiting()
    ]}


def join(state, player, body, duel_id):
    with state.duels.locked(duel_id) as duel:
        duel.join(player)
        return 200, _duel_view(duel)


def read_duel(state, player, body, duel_id):
    with state.duels.locked(duel_id) as duel:
        duel.require_player(player.id)
        return 200, _duel_view(duel)


def set_secret(state, player, body, duel_id):
    raw, problem = read_field(body, "secret", "secret code",
                              'Please send your colours as "secret".')
    with state.duels.locked(duel_id) as duel:
        # 403 and 409 are reported ahead of a bad body (400).
        duel.check_can_set_secret(player.id)
        if problem:
            raise BadBody(problem)
        duel.set_secret(player.id, raw)
        return 200, _duel_view(duel)


def make_guess(state, player, body, duel_id):
    raw, problem = read_field(body, "guess", "guess",
                              'Please send your colours as "guess".')
    with state.duels.locked(duel_id) as duel:
        duel.check_can_guess(player.id)
        if problem:
            raise BadBody(problem)
        feedback = duel.make_guess(player.id, raw)
        return 200, {
            "feedback": feedback_view(feedback),
            "status": duel.status,
            "turn": duel.turn,
            "guessesLeft": duel.guesses_left(player.id),
        }


def _duel_view(duel):
    """The only place duel secrets are written: once the duel is over."""
    view = {
        "id": duel.id,
        "status": duel.status,
        "players": [{
            "playerId": player.id,
            "name": player.name,
            "secretSet": player.id in duel.secrets,
            "guesses": history_view(duel.history[player.id]),
        } for player in duel.players],
        "turn": duel.turn,
        "winner": duel.winner,
        "draw": duel.draw,
        "maxGuesses": duel.max_guesses,
    }
    if duel.status == FINISHED:
        view["secrets"] = {player_id: list(code)
                           for player_id, code in duel.secrets.items()}
    return view
