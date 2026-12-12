"""One duel: its state and its transitions.

Seats, secrets and guesses are stored. Status, turn and result are derived from
them, so they cannot disagree.
"""

from . import rules
from .game import Record

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"


class Conflict(Exception):
    """The duel is not in a state that allows this."""


class NotAPlayer(Exception):
    """The player is not one of the duel's two."""


class Seat:
    def __init__(self, player):
        self.player = player
        self.secret = None
        self.records = []

    @property
    def cracked(self):
        """Whether this player has cracked the other's code."""
        return any(r.exact == rules.CODE_LENGTH for r in self.records)


class Duel:
    def __init__(self, duel_id, host, max_guesses=rules.MAX_GUESSES):
        self.id = duel_id
        self.max_guesses = max_guesses
        self.seats = [Seat(host)]  # the host first, then the joiner

    @property
    def status(self):
        if len(self.seats) < 2:
            return WAITING
        host, joiner = self.seats
        if host.secret is None or joiner.secret is None:
            return SETUP
        round_complete = len(host.records) == len(joiner.records)
        if round_complete and (host.cracked or joiner.cracked
                               or len(host.records) >= self.max_guesses):
            return FINISHED
        return IN_PROGRESS

    @property
    def turn(self):
        """The player to guess next, or None. The joiner starts each round."""
        if self.status != IN_PROGRESS:
            return None
        host, joiner = self.seats
        return joiner.player if len(host.records) == len(joiner.records) else host.player

    @property
    def winner(self):
        if self.status != FINISHED:
            return None
        cracked = [seat.player for seat in self.seats if seat.cracked]
        return cracked[0] if len(cracked) == 1 else None

    @property
    def draw(self):
        return self.status == FINISHED and self.winner is None

    def seat_of(self, player):
        for seat in self.seats:
            if seat.player.id == player.id:
                return seat
        raise NotAPlayer(player.id)

    def guesses_left(self, player):
        return self.max_guesses - len(self.seat_of(player).records)

    def join(self, player):
        if self.status != WAITING:
            raise Conflict("this duel is not waiting for a player")
        if player.id == self.seats[0].player.id:
            raise Conflict("you cannot join your own duel")
        self.seats.append(Seat(player))

    def check_may_set_secret(self, player):
        """Return the player's seat if they may set a secret now."""
        seat = self.seat_of(player)
        if self.status != SETUP or seat.secret is not None:
            raise Conflict("you cannot set a secret now")
        return seat

    def set_secret(self, player, raw_secret):
        seat = self.check_may_set_secret(player)
        seat.secret = rules.parse_code(raw_secret, "secret")

    def check_may_guess(self, player):
        """Return the player's seat if it is their turn."""
        seat = self.seat_of(player)
        if self.status != IN_PROGRESS:
            raise Conflict("the duel is not in progress")
        if self.turn != seat.player:
            raise Conflict("it is not your turn")
        return seat

    def guess(self, player, raw_guess):
        """Score a guess against the other player's secret and record it."""
        seat = self.check_may_guess(player)
        other = next(s for s in self.seats if s is not seat)
        guess = rules.parse_code(raw_guess)
        record = Record(guess, *rules.score(other.secret, guess))
        seat.records.append(record)
        return record
