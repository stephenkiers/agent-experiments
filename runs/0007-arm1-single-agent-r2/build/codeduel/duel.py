"""Duels between two players and where they are kept (in memory for now).

The joiner guesses first and the host second; one guess from each makes a
round. A duel is only decided at the end of a round, so both players always
have had the same number of guesses.
"""

import threading
import uuid

from . import rules
from .game import MAX_GUESSES

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"

HOST = 0
JOINER = 1


class DuelNotFound(LookupError):
    pass


class NotInDuel(Exception):
    pass


class DuelConflict(Exception):
    """Not allowed right now. The message is shown to children."""


class Seat:
    """One player's side of a duel."""

    def __init__(self, player):
        self.player = player
        self.secret = None
        self.history = []  # (guess, exact, partial)

    @property
    def cracked(self):
        """Whether this player has found the other player's secret."""
        return bool(self.history) and self.history[-1][1] == rules.CODE_LENGTH


class Duel:
    def __init__(self, host):
        self.id = uuid.uuid4().hex
        self.seats = [Seat(host)]
        self.max_guesses = MAX_GUESSES
        self.status = WAITING
        self.turn = None  # HOST or JOINER while in progress
        self.winner = None  # Player, once there is one
        self.draw = False

    @property
    def host(self):
        return self.seats[HOST].player

    def seat_of(self, player):
        for index, seat in enumerate(self.seats):
            if seat.player.id == player.id:
                return index
        raise NotInDuel

    def join(self, player):
        if player.id == self.host.id:
            raise DuelConflict("This is your own duel. Wait for someone to join.")
        if self.status != WAITING:
            raise DuelConflict("Someone else has already joined this duel.")
        self.seats.append(Seat(player))
        self.status = SETUP

    def set_secret(self, player, raw):
        seat = self.seats[self.seat_of(player)]
        if self.status == WAITING:
            raise DuelConflict("Wait for someone to join first.")
        if seat.secret is not None:
            raise DuelConflict("Your secret code is locked in.")
        seat.secret = rules.parse_guess(raw)
        if all(s.secret is not None for s in self.seats):
            self.status = IN_PROGRESS
            self.turn = JOINER

    def guess(self, player, raw):
        """Play one turn. An invalid guess raises and does not use up a turn."""
        index = self.seat_of(player)
        if self.status == FINISHED:
            raise DuelConflict("This duel is over. Start a new one!")
        if self.status != IN_PROGRESS:
            raise DuelConflict("The duel has not started yet.")
        if index != self.turn:
            raise DuelConflict("It is not your turn yet.")
        guess = rules.parse_guess(raw)
        seat, other = self.seats[index], self.seats[1 - index]
        exact, partial = rules.score(other.secret, guess)
        seat.history.append((guess, exact, partial))
        if index == JOINER:
            self.turn = HOST
        else:
            self._end_round()
        return exact, partial

    def guesses_left(self, player):
        return self.max_guesses - len(self.seats[self.seat_of(player)].history)

    def _end_round(self):
        winners = [seat.player for seat in self.seats if seat.cracked]
        out_of_guesses = len(self.seats[HOST].history) == self.max_guesses
        if not winners and not out_of_guesses:
            self.turn = JOINER
            return
        self.status = FINISHED
        self.turn = None
        if len(winners) == 1:
            self.winner = winners[0]
        else:
            self.draw = True


class DuelStore:
    """All duels, safe to use from many request threads.

    Methods return plain dicts built while the lock is held, so a reply never
    mixes the states from before and after another player's request.
    """

    def __init__(self):
        self._duels = {}  # in the order they were opened
        self._lock = threading.Lock()

    def create(self, host):
        with self._lock:
            duel = Duel(host)
            self._duels[duel.id] = duel
            return _state_view(duel)

    def lobby(self):
        with self._lock:
            return {"duels": [
                {"id": duel.id, "host": _player_view(duel.host)}
                for duel in self._duels.values() if duel.status == WAITING
            ]}

    def get(self, duel_id, player):
        with self._lock:
            duel = self._find(duel_id)
            duel.seat_of(player)  # only its players may look
            return _state_view(duel)

    def join(self, duel_id, player):
        with self._lock:
            duel = self._find(duel_id)
            duel.join(player)
            return _state_view(duel)

    def set_secret(self, duel_id, player, raw):
        with self._lock:
            duel = self._find(duel_id)
            duel.set_secret(player, raw)
            return _state_view(duel)

    def guess(self, duel_id, player, raw):
        with self._lock:
            duel = self._find(duel_id)
            exact, partial = duel.guess(player, raw)
            return {
                "feedback": {"exact": exact, "partial": partial},
                "status": duel.status,
                "turn": _turn_view(duel),
                "guessesLeft": duel.guesses_left(player),
            }

    def _find(self, duel_id):
        try:
            return self._duels[duel_id]
        except KeyError:
            raise DuelNotFound(duel_id) from None


def _player_view(player):
    return {"playerId": player.id, "name": player.name}


def _turn_view(duel):
    return None if duel.turn is None else duel.seats[duel.turn].player.id


def _state_view(duel):
    view = {
        "id": duel.id,
        "status": duel.status,
        "players": [
            {
                **_player_view(seat.player),
                "secretSet": seat.secret is not None,
                "guesses": [
                    {"guess": list(guess), "feedback": {"exact": exact, "partial": partial}}
                    for guess, exact, partial in seat.history
                ],
            }
            for seat in duel.seats
        ],
        "turn": _turn_view(duel),
        "winner": duel.winner.id if duel.winner else None,
        "draw": duel.draw,
        "maxGuesses": duel.max_guesses,
    }
    # The only place a duel secret is ever put into a reply.
    if duel.status == FINISHED:
        view["secrets"] = {seat.player.id: list(seat.secret) for seat in duel.seats}
    return view
