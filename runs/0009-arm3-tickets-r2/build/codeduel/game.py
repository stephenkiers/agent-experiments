"""One game: its history, turn limit, status and when the secret is visible."""

import threading
from dataclasses import dataclass
from typing import Optional

from codeduel import rules
from codeduel.rules import MAX_GUESSES, Feedback

IN_PROGRESS, WON, LOST = "in_progress", "won", "lost"


class GameFinished(Exception):
    """A guess was made on a game that is already won or lost."""


@dataclass(frozen=True)
class Turn:
    guess: tuple  # 4 colours
    feedback: Feedback


@dataclass(frozen=True)
class Snapshot:
    """A game at one moment. It does not change when the game moves on."""

    id: str
    status: str
    max_guesses: int
    turns: tuple  # of Turn, oldest first
    secret: Optional[tuple]  # None while in progress

    @property
    def guesses_left(self) -> int:
        return self.max_guesses - len(self.turns)


class Game:
    """A game in play. Safe to use from several threads."""

    def __init__(self, game_id, secret, max_guesses=MAX_GUESSES):
        self._id = game_id
        self._secret = tuple(secret)
        self._max_guesses = max_guesses
        self._turns = []
        self._status = IN_PROGRESS
        self._lock = threading.Lock()

    def guess(self, colours) -> Snapshot:
        """Play an already validated guess, or raise GameFinished."""
        with self._lock:
            if self._status != IN_PROGRESS:
                raise GameFinished("this game is already finished")
            guess = tuple(colours)
            feedback = rules.score(self._secret, guess)
            self._turns.append(Turn(guess, feedback))
            if feedback.exact == len(self._secret):
                self._status = WON
            elif len(self._turns) >= self._max_guesses:
                self._status = LOST
            return self._build_snapshot()

    def snapshot(self) -> Snapshot:
        with self._lock:
            return self._build_snapshot()

    def _build_snapshot(self) -> Snapshot:
        # The caller must hold self._lock.
        return Snapshot(
            id=self._id,
            status=self._status,
            max_guesses=self._max_guesses,
            turns=tuple(self._turns),
            secret=None if self._status == IN_PROGRESS else self._secret,
        )
