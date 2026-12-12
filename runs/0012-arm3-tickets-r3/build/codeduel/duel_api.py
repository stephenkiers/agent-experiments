"""Duel endpoints: checks and response shapes. The rules live in duel.py."""
from . import rules
from .duel import FINISHED, IN_PROGRESS, WAITING
from .replies import error, read_object

UNKNOWN_DUEL = "We can't find that duel."
NOT_YOUR_DUEL = "You are not playing in this duel."
OWN_DUEL = "You can't join your own duel."
NOT_JOINABLE = "This duel can't be joined any more."
NO_OPPONENT = "Wait for another player to join first."
SECRET_LOCKED = "Your secret code is already locked in."
NOT_STARTED = "The duel hasn't started yet."
DUEL_OVER = "This duel is over."
NOT_YOUR_TURN = "It's not your turn yet."
UNREADABLE_SECRET = "We couldn't read your secret code. Please try again."
UNREADABLE_GUESS = "We couldn't read your guess. Please try again."


def _add_secrets(view, duel):
    """The only place secrets enter a duel response."""
    if duel.status == FINISHED:
        view["secrets"] = {seat.player.id: list(seat.secret)
                           for seat in duel.seats}
    return view


def _player_view(player):
    return {"playerId": player.id, "name": player.name}


def _seat_view(seat):
    return dict(
        _player_view(seat.player),
        secretSet=seat.secret is not None,
        guesses=[{"guess": list(guess), "feedback": dict(fb._asdict())}
                 for guess, fb in seat.history])


def _duel_view(duel):
    return _add_secrets({
        "id": duel.id,
        "status": duel.status,
        "players": [_seat_view(seat) for seat in duel.seats],
        "turn": duel.turn,
        "winner": duel.winner,
        "draw": duel.draw,
        "maxGuesses": duel.max_guesses,
    }, duel)


def _read_code(body, key, unreadable):
    """(code, None) for a valid code in body[key], else (None, 400 reply)."""
    data = read_object(body)
    if data is None:
        return None, error(400, unreadable)
    try:
        return rules.parse_guess(data.get(key)), None
    except rules.InvalidGuess as invalid:
        return None, error(400, str(invalid))


class DuelApi:
    def __init__(self, duels):
        self._duels = duels
        # (pattern, method, action); every one needs a player.
        self.routes = (
            (r"/duels", "POST", self._create),
            (r"/lobby", "GET", self._lobby),
            (r"/duels/([^/]+)", "GET", self._show),
            (r"/duels/([^/]+)/join", "POST", self._join),
            (r"/duels/([^/]+)/secret", "POST", self._set_secret),
            (r"/duels/([^/]+)/guesses", "POST", self._guess),
        )

    def _create(self, player, body):
        with self._duels.create(player) as duel:
            return 201, _duel_view(duel)

    def _lobby(self, player, body):
        return 200, {"duels": [
            {"id": duel_id, "host": _player_view(host)}
            for duel_id, host in self._duels.waiting()]}

    def _show(self, player, body, duel_id):
        with self._duels.open(duel_id) as duel:
            if duel is None:
                return error(404, UNKNOWN_DUEL)
            if duel.seat(player.id) is None:
                return error(403, NOT_YOUR_DUEL)
            return 200, _duel_view(duel)

    def _join(self, player, body, duel_id):
        with self._duels.open(duel_id) as duel:
            if duel is None:
                return error(404, UNKNOWN_DUEL)
            if not duel.can_join(player.id):
                is_host = duel.seats[0].player.id == player.id
                return error(409, OWN_DUEL if is_host else NOT_JOINABLE)
            duel.join(player)
            return 200, _duel_view(duel)

    def _set_secret(self, player, body, duel_id):
        with self._duels.open(duel_id) as duel:
            if duel is None:
                return error(404, UNKNOWN_DUEL)
            seat = duel.seat(player.id)
            if seat is None:
                return error(403, NOT_YOUR_DUEL)
            if not duel.can_set_secret(player.id):
                return error(409, NO_OPPONENT if duel.status == WAITING
                             else SECRET_LOCKED)
            code, rejection = _read_code(body, "secret", UNREADABLE_SECRET)
            if rejection:
                return rejection
            duel.set_secret(player.id, code)
            return 200, _duel_view(duel)

    def _guess(self, player, body, duel_id):
        with self._duels.open(duel_id) as duel:
            if duel is None:
                return error(404, UNKNOWN_DUEL)
            if duel.seat(player.id) is None:
                return error(403, NOT_YOUR_DUEL)
            if not duel.can_guess(player.id):
                if duel.status == FINISHED:
                    return error(409, DUEL_OVER)
                return error(409, NOT_YOUR_TURN if duel.status == IN_PROGRESS
                             else NOT_STARTED)
            guess, rejection = _read_code(body, "guess", UNREADABLE_GUESS)
            if rejection:
                return rejection
            feedback = duel.add_guess(player.id, guess)
            return 200, {
                "feedback": dict(feedback._asdict()),
                "status": duel.status,
                "turn": duel.turn,
                "guessesLeft": duel.guesses_left(player.id),
            }
