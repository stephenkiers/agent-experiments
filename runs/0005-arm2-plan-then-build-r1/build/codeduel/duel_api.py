"""Player and duel endpoints, and the JSON shapes of duels.

Errors are raised here and turned into status codes by `api`.
"""

from .duel import FINISHED
from .http_json import error, feedback_view, read_field


def player_view(player):
    return {"playerId": player.id, "name": player.name}


def turn_view(duel):
    turn = duel.turn
    return turn.id if turn else None


def duel_view(duel):
    """The duel state. The only place duel secrets are revealed."""
    winner = duel.winner
    view = {
        "id": duel.id,
        "status": duel.status,
        "players": [
            player_view(seat.player) | {
                "secretSet": seat.secret is not None,
                "guesses": [
                    {"guess": list(r.guess), "feedback": feedback_view(r)}
                    for r in seat.records
                ],
            }
            for seat in duel.seats
        ],
        "turn": turn_view(duel),
        "winner": winner.id if winner else None,
        "draw": duel.draw,
        "maxGuesses": duel.max_guesses,
    }
    if duel.status == FINISHED:
        view["secrets"] = {seat.player.id: list(seat.secret) for seat in duel.seats}
    return view


class DuelApi:
    def __init__(self, players, duels):
        self._players = players
        self._duels = duels

    def register(self, body):
        player, token = self._players.register(read_field(body, "name", "string"))
        return 201, player_view(player) | {"token": token}

    def handle(self, action, duel_id, body, authorization):
        """Run one of the endpoints that need a token."""
        player = self._authenticate(authorization)
        if player is None:
            return error(401, "a valid token is needed")
        match action:
            case "create":
                with self._duels.create(player) as duel:
                    return 201, duel_view(duel)
            case "lobby":
                return 200, {"duels": [
                    {"id": waiting_id, "host": player_view(host)}
                    for waiting_id, host in self._duels.waiting()
                ]}
        with self._duels.locked(duel_id) as duel:
            match action:
                case "show":
                    duel.seat_of(player)
                case "join":
                    duel.join(player)
                case "secret":
                    # A conflict is reported before anything wrong with the body.
                    duel.check_may_set_secret(player)
                    duel.set_secret(player, read_field(body, "secret", "list"))
                case "guess":
                    duel.check_may_guess(player)
                    record = duel.guess(player, read_field(body, "guess", "list"))
                    return 200, {
                        "feedback": feedback_view(record),
                        "status": duel.status,
                        "turn": turn_view(duel),
                        "guessesLeft": duel.guesses_left(player),
                    }
            return 200, duel_view(duel)

    def _authenticate(self, authorization):
        parts = (authorization or "").split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return None
        return self._players.by_token(parts[1])
