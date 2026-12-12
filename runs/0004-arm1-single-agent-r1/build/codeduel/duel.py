"""Rules of a two-player duel. Knows nothing about HTTP or storage.

The player who joined guesses first, then the players alternate. A duel is only
decided at the end of a round (both have had the same number of guesses), so the
host always gets a reply to a cracked code. If both crack it in the same round,
or neither does within the guess limit, it is a draw.
"""

from .game import CODE_LENGTH, MAX_GUESSES, parse_code, score

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"


class DuelConflict(Exception):
    """The action is not allowed at this point in the duel."""


class NotInDuel(Exception):
    pass


class Seat:
    """One player's side of a duel."""

    def __init__(self, player):
        self.player_id = player.id
        self.name = player.name
        self.secret = None
        self.guesses = []  # (code, (exact, partial)), against the other secret

    @property
    def cracked(self):
        return bool(self.guesses) and self.guesses[-1][1][0] == CODE_LENGTH


class Duel:
    def __init__(self, host, max_guesses=MAX_GUESSES):
        self.max_guesses = max_guesses
        self.seats = [Seat(host)]  # the host is always first
        self.status = WAITING
        self.turn = None  # player id
        self.winner = None  # player id
        self.draw = False

    @property
    def host(self):
        return self.seats[0]

    @property
    def finished(self):
        return self.status == FINISHED

    def seat(self, player_id):
        for seat in self.seats:
            if seat.player_id == player_id:
                return seat
        raise NotInDuel()

    def guesses_left(self, player_id):
        return self.max_guesses - len(self.seat(player_id).guesses)

    def join(self, player):
        if player.id == self.host.player_id:
            raise DuelConflict("You cannot join your own duel.")
        if self.status != WAITING:
            raise DuelConflict("Someone else is already playing this duel.")
        self.seats.append(Seat(player))
        self.status = SETUP

    def set_secret(self, player_id, value):
        seat = self.seat(player_id)
        if self.status == WAITING:
            raise DuelConflict("Wait for another player to join first.")
        if seat.secret is not None:
            raise DuelConflict("Your secret code is locked in.")
        if self.status != SETUP:
            raise DuelConflict("It is too late to set a secret code.")
        seat.secret = parse_code(value)
        if all(s.secret is not None for s in self.seats):
            self.status = IN_PROGRESS
            self.turn = self.seats[1].player_id

    def check_turn(self, player_id):
        self.seat(player_id)
        if self.status != IN_PROGRESS:
            raise DuelConflict("You cannot guess in this duel right now.")
        if self.turn != player_id:
            raise DuelConflict("It is not your turn yet.")

    def guess(self, player_id, value):
        """Play one turn. A rejected guess does not use up the turn."""
        self.check_turn(player_id)
        host, joiner = self.seats
        seat, other = (host, joiner) if player_id == host.player_id else (joiner, host)
        code = parse_code(value)
        feedback = score(other.secret, code)
        seat.guesses.append((code, feedback))
        if seat is joiner:  # first half of the round
            self.turn = host.player_id
        else:
            self._end_round()
        return feedback

    def _end_round(self):
        host, joiner = self.seats
        cracked = [s for s in self.seats if s.cracked]
        if not cracked and len(host.guesses) < self.max_guesses:
            self.turn = joiner.player_id
            return
        self.status = FINISHED
        self.turn = None
        if len(cracked) == 1:
            self.winner = cracked[0].player_id
        else:
            self.draw = True
