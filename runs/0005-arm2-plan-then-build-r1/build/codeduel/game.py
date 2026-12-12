"""One game: its state and its transitions."""

from dataclasses import dataclass

from . import rules

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class GameFinished(Exception):
    """A guess was made on a game that is already over."""


@dataclass(frozen=True)
class Record:
    guess: tuple
    exact: int
    partial: int


class Game:
    def __init__(self, game_id, secret, max_guesses=rules.MAX_GUESSES):
        self.id = game_id
        self.secret = tuple(secret)
        self.max_guesses = max_guesses
        self.records = []

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.records)

    @property
    def status(self):
        if self.records and self.records[-1].exact == len(self.secret):
            return WON
        if self.guesses_left <= 0:
            return LOST
        return IN_PROGRESS

    @property
    def finished(self):
        return self.status != IN_PROGRESS

    def submit(self, raw_guess):
        """Score a guess and record it. An invalid guess changes nothing."""
        if self.finished:
            raise GameFinished("the game is already finished")
        guess = rules.parse_code(raw_guess)
        record = Record(guess, *rules.score(self.secret, guess))
        self.records.append(record)
        return record
