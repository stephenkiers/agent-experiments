"""One practice game: its state and the order of play."""

import threading
from dataclasses import dataclass

from . import rules

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class GameFinished(Exception):
    """A guess was made on a game that is already won or lost."""


@dataclass(frozen=True)
class Turn:
    guess: tuple
    exact: int
    partial: int


@dataclass(frozen=True)
class GameState:
    """A snapshot of a game. It does not change after it is made."""

    id: str
    status: str
    max_guesses: int
    guesses: tuple
    secret: tuple

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.guesses)


class Game:
    def __init__(self, game_id, secret):
        self.id = game_id
        self._secret = tuple(secret)
        self._turns = []
        self._status = IN_PROGRESS
        self._lock = threading.Lock()

    def make_guess(self, raw):
        """Play one turn and return the new state.

        Raises GameFinished or rules.InvalidGuess without using up a turn.
        """
        with self._lock:
            if self._status != IN_PROGRESS:
                raise GameFinished()
            guess = rules.parse_guess(raw)
            exact, partial = rules.score(self._secret, guess)
            self._turns.append(Turn(guess, exact, partial))
            if exact == len(self._secret):
                self._status = WON
            elif len(self._turns) >= rules.MAX_GUESSES:
                self._status = LOST
            return self._snapshot()

    def state(self):
        with self._lock:
            return self._snapshot()

    def _snapshot(self):
        return GameState(
            id=self.id,
            status=self._status,
            max_guesses=rules.MAX_GUESSES,
            guesses=tuple(self._turns),
            secret=self._secret,
        )
