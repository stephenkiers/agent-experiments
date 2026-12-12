"""State of a single duel: seats, turns and result."""
from . import rules

WAITING, SETUP, IN_PROGRESS, FINISHED = (
    "waiting", "setup", "in_progress", "finished")


class NotAllowed(Exception):
    """Raised for an action the duel's current state does not permit."""


class Seat:
    def __init__(self, player):
        self.player = player
        self.secret = None
        self.history = []  # (guess, Feedback), oldest first


class Duel:
    """Only the seats are stored; everything else is worked out from them."""

    def __init__(self, duel_id, host, max_guesses=rules.MAX_GUESSES):
        self.id = duel_id
        self.max_guesses = max_guesses
        self.seats = [Seat(host)]  # the host, then the joiner

    @property
    def status(self):
        if len(self.seats) < 2:
            return WAITING
        if any(seat.secret is None for seat in self.seats):
            return SETUP
        return IN_PROGRESS if self._result() is None else FINISHED

    @property
    def turn(self):
        if self.status != IN_PROGRESS:
            return None
        host, joiner = self.seats
        # The joiner opens every round.
        if len(host.history) == len(joiner.history):
            return joiner.player.id
        return host.player.id

    @property
    def winner(self):
        result = self._result()
        if result and len(result) == 1:
            return result[0]
        return None

    @property
    def draw(self):
        result = self._result()
        return result is not None and len(result) != 1

    def _result(self):
        """None while undecided, else the ids of those who cracked the code.

        One id is a win; two, or none once the guesses run out, is a draw.
        """
        if len(self.seats) < 2:
            return None
        host, joiner = self.seats
        rounds = len(host.history)
        # Only a finished round can decide the duel.
        if rounds == 0 or rounds != len(joiner.history):
            return None
        crackers = tuple(
            seat.player.id
            for seat, other in ((host, joiner), (joiner, host))
            if seat.history[-1][0] == other.secret)
        if crackers or rounds >= self.max_guesses:
            return crackers
        return None

    def seat(self, player_id):
        for seat in self.seats:
            if seat.player.id == player_id:
                return seat
        return None

    def guesses_left(self, player_id):
        return self.max_guesses - len(self.seat(player_id).history)

    def can_join(self, player_id):
        return self.status == WAITING and self.seat(player_id) is None

    def join(self, player):
        if not self.can_join(player.id):
            raise NotAllowed()
        self.seats.append(Seat(player))

    def can_set_secret(self, player_id):
        seat = self.seat(player_id)
        return (self.status == SETUP and seat is not None
                and seat.secret is None)

    def set_secret(self, player_id, code):
        """Lock in a code already validated by rules.parse_guess."""
        if not self.can_set_secret(player_id):
            raise NotAllowed()
        self.seat(player_id).secret = tuple(code)

    def can_guess(self, player_id):
        return self.status == IN_PROGRESS and self.turn == player_id

    def add_guess(self, player_id, guess):
        """Play a guess already validated by rules.parse_guess."""
        if not self.can_guess(player_id):
            raise NotAllowed()
        seat = self.seat(player_id)
        opponent = next(s for s in self.seats if s is not seat)
        feedback = rules.score(opponent.secret, guess)
        seat.history.append((tuple(guess), feedback))
        return feedback
