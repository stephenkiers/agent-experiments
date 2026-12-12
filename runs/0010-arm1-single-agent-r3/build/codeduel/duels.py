"""Duels between two players, kept in memory.

The player who joined guesses first, then the two take turns. A round is one
guess each, and a duel is only decided at the end of a round, so the host
always gets to answer a winning guess.
"""

import threading
import uuid

from . import rules

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"


class UnknownDuel(LookupError):
    pass


class NotYourDuel(Exception):
    pass


class Conflict(Exception):
    """The duel is not in a state that allows this. The message is shown to the player."""


class Seat:
    """One player's side of a duel."""

    def __init__(self, player):
        self.player = player
        self.secret = None
        self.guesses = []

    @property
    def cracked(self):
        return any(turn["feedback"]["exact"] == rules.CODE_LENGTH for turn in self.guesses)

    def state(self):
        # Never add the secret here: see Duel.state.
        return {**self.player.public(),
                "secretSet": self.secret is not None,
                "guesses": list(self.guesses)}


class Duel:
    def __init__(self, host):
        self.id = uuid.uuid4().hex
        self.max_guesses = rules.MAX_GUESSES
        self.status = WAITING
        self.seats = [Seat(host)]  # the host is always first
        self.turn = None  # the Seat whose turn it is
        self.winner = None  # a Seat
        self.draw = False

    @property
    def host(self):
        return self.seats[0].player

    def seat_of(self, player):
        for seat in self.seats:
            if seat.player.id == player.id:
                return seat
        raise NotYourDuel

    def join(self, player):
        if player.id == self.host.id:
            raise Conflict("You cannot join your own duel.")
        if self.status != WAITING:
            raise Conflict("This duel already has two players.")
        self.seats.append(Seat(player))
        self.status = SETUP

    def set_secret(self, player, raw):
        seat = self.seat_of(player)
        if self.status != SETUP or seat.secret is not None:
            raise Conflict("You cannot set a secret code now.")
        seat.secret = rules.parse_code(raw)
        if all(s.secret is not None for s in self.seats):
            self.status = IN_PROGRESS
            self.turn = self.seats[1]

    def guess(self, player, raw):
        """Play one turn and return what the guesser is told.

        A rejected guess does not use up a turn.
        """
        seat = self.seat_of(player)
        if self.status != IN_PROGRESS:
            raise Conflict("You cannot guess in this duel now.")
        if seat is not self.turn:
            raise Conflict("It is not your turn yet.")
        guess = rules.parse_code(raw)
        host, joiner = self.seats
        opponent = joiner if seat is host else host
        feedback = rules.score(opponent.secret, guess)
        seat.guesses.append({"guess": guess, "feedback": feedback})
        if seat is joiner:
            self.turn = host
        else:
            self._end_round()
        return {
            "feedback": feedback,
            "status": self.status,
            "turn": self._turn_id(),
            "guessesLeft": self.max_guesses - len(seat.guesses),
        }

    def _end_round(self):
        solvers = [seat for seat in self.seats if seat.cracked]
        out_of_guesses = len(self.seats[0].guesses) == self.max_guesses
        if not solvers and not out_of_guesses:
            self.turn = self.seats[1]
            return
        self.status = FINISHED
        self.turn = None
        if len(solvers) == 1:
            self.winner = solvers[0]
        else:
            self.draw = True

    def _turn_id(self):
        return self.turn.player.id if self.turn else None

    def state(self):
        view = {
            "id": self.id,
            "status": self.status,
            "players": [seat.state() for seat in self.seats],
            "turn": self._turn_id(),
            "winner": self.winner.player.id if self.winner else None,
            "draw": self.draw,
            "maxGuesses": self.max_guesses,
        }
        # The only place a secret leaves a duel.
        if self.status == FINISHED:
            view["secrets"] = {s.player.id: list(s.secret) for s in self.seats}
        return view


class DuelStore:
    """Safe to use from many threads at once."""

    def __init__(self):
        self._duels = {}
        self._lock = threading.Lock()

    def create(self, host):
        duel = Duel(host)
        with self._lock:
            self._duels[duel.id] = duel
            return duel.state()

    def lobby(self):
        with self._lock:
            return [{"id": duel.id, "host": duel.host.public()}
                    for duel in self._duels.values() if duel.status == WAITING]

    def state(self, duel_id, player):
        with self._lock:
            duel = self._find(duel_id)
            duel.seat_of(player)  # only its players may look
            return duel.state()

    def join(self, duel_id, player):
        with self._lock:
            duel = self._find(duel_id)
            duel.join(player)
            return duel.state()

    def set_secret(self, duel_id, player, raw):
        with self._lock:
            duel = self._find(duel_id)
            duel.set_secret(player, raw)
            return duel.state()

    def guess(self, duel_id, player, raw):
        with self._lock:
            return self._find(duel_id).guess(player, raw)

    def _find(self, duel_id):
        try:
            return self._duels[duel_id]
        except KeyError:
            raise UnknownDuel(duel_id) from None
