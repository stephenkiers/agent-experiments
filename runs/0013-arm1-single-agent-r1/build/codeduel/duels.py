"""Duel rules for Code Duel. Two players each set a secret and take turns guessing the other's.

No HTTP here. Every public method on DuelStore returns plain data (dicts) that is ready to send
as JSON, and does so while holding the lock, so a response always shows one consistent state.
"""

import threading
import uuid
from dataclasses import dataclass, field

from .errors import BadRequest, Conflict, Forbidden, NotFound
from .game import CODE_LENGTH, COLOURS, MAX_GUESSES, score

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"


@dataclass
class Seat:
    """One player's place in a duel: their secret code and the guesses they have made."""

    player_id: str
    name: str
    secret: list = None
    guesses: list = field(default_factory=list)  # entries: {"guess": [...], "feedback": {...}}


@dataclass
class Duel:
    id: str
    players: list  # Seats; the host is first
    max_guesses: int = MAX_GUESSES
    status: str = WAITING
    turn: str = None  # playerId whose turn it is, or None
    winner: str = None  # playerId, or None
    draw: bool = False

    def seat_for(self, player_id):
        for seat in self.players:
            if seat.player_id == player_id:
                return seat
        return None

    def opponent(self, seat):
        return next(s for s in self.players if s is not seat)

    def guesses_left(self, seat):
        return self.max_guesses - len(seat.guesses)

    def next_turn(self, seat):
        """Who guesses next after `seat` has guessed without cracking the code.

        The turn passes to the opponent while they have guesses left. If they are out of
        guesses, the same player keeps going. If neither has guesses left, nobody has the turn.
        """
        other = self.opponent(seat)
        if self.guesses_left(other) > 0:
            return other.player_id
        if self.guesses_left(seat) > 0:
            return seat.player_id
        return None


def validate_code(value, label):
    """Return the code as a list of colours, or raise BadRequest. `label` is "guess" or "secret"."""
    if not isinstance(value, list) or len(value) != CODE_LENGTH:
        raise BadRequest(f"{label} must be a list of {CODE_LENGTH} colours")
    for peg in value:
        if peg not in COLOURS:
            raise BadRequest(f"unknown colour: {peg!r}; use one of {', '.join(COLOURS)}")
    return list(value)


def _state(duel):
    """The duel state as sent to any player. Secrets appear only once the duel is finished."""
    body = {
        "id": duel.id,
        "status": duel.status,
        "players": [
            {
                "playerId": seat.player_id,
                "name": seat.name,
                "secretSet": seat.secret is not None,
                "guesses": [
                    {"guess": list(g["guess"]), "feedback": dict(g["feedback"])} for g in seat.guesses
                ],
            }
            for seat in duel.players
        ],
        "turn": duel.turn,
        "winner": duel.winner,
        "draw": duel.draw,
        "maxGuesses": duel.max_guesses,
    }
    if duel.status == FINISHED:
        body["secrets"] = {s.player_id: list(s.secret) for s in duel.players}
    return body


class DuelStore:
    """Holds duels in memory. One lock guards all duel state, so concurrent requests stay consistent."""

    def __init__(self):
        self._duels = {}  # insertion order is creation order, which the lobby relies on
        self._lock = threading.RLock()

    def _find(self, duel_id):
        duel = self._duels.get(duel_id)
        if duel is None:
            raise NotFound("no such duel")
        return duel

    def _find_for_player(self, duel_id, player):
        """Find a duel the player is in. Unknown duels are 404; duels the player is not in are 403."""
        duel = self._find(duel_id)
        if duel.seat_for(player.id) is None:
            raise Forbidden("you are not a player in this duel")
        return duel

    def create(self, host):
        with self._lock:
            duel = Duel(
                id=uuid.uuid4().hex,
                players=[Seat(player_id=host.id, name=host.name)],
            )
            self._duels[duel.id] = duel
            return _state(duel)

    def lobby(self):
        with self._lock:
            return {
                "duels": [
                    {
                        "id": duel.id,
                        "host": {
                            "playerId": duel.players[0].player_id,
                            "name": duel.players[0].name,
                        },
                    }
                    for duel in self._duels.values()
                    if duel.status == WAITING
                ]
            }

    def get(self, duel_id, player):
        with self._lock:
            return _state(self._find_for_player(duel_id, player))

    def join(self, duel_id, player):
        with self._lock:
            duel = self._find(duel_id)
            if duel.status != WAITING:
                raise Conflict("this duel is not waiting for a second player")
            if duel.players[0].player_id == player.id:
                raise Conflict("you cannot join your own duel")
            duel.players.append(Seat(player_id=player.id, name=player.name))
            duel.status = SETUP
            return _state(duel)

    def set_secret(self, duel_id, player, secret):
        with self._lock:
            duel = self._find_for_player(duel_id, player)
            seat = duel.seat_for(player.id)
            if duel.status != SETUP:
                raise Conflict("secrets can only be set once both players have joined")
            if seat.secret is not None:
                raise Conflict("your secret is already set")
            seat.secret = validate_code(secret, "secret")
            if all(s.secret is not None for s in duel.players):
                duel.status = IN_PROGRESS
                duel.turn = duel.players[0].player_id  # the host guesses first
            return _state(duel)

    def guess(self, duel_id, player, guess):
        """Score a guess against the other player's secret. Returns the guess response body."""
        with self._lock:
            duel = self._find_for_player(duel_id, player)
            seat = duel.seat_for(player.id)
            if duel.status != IN_PROGRESS:
                raise Conflict("this duel is not in progress")
            if duel.turn != player.id:
                raise Conflict("it is not your turn")
            guess = validate_code(guess, "guess")
            exact, partial = score(duel.opponent(seat).secret, guess)
            feedback = {"exact": exact, "partial": partial}
            seat.guesses.append({"guess": guess, "feedback": feedback})

            if exact == CODE_LENGTH:
                duel.status = FINISHED
                duel.winner = player.id
                duel.turn = None
            else:
                duel.turn = duel.next_turn(seat)
                if duel.turn is None:
                    duel.status = FINISHED
                    duel.draw = True

            return {
                "feedback": feedback,
                "status": duel.status,
                "turn": duel.turn,
                "guessesLeft": duel.guesses_left(seat),
            }
