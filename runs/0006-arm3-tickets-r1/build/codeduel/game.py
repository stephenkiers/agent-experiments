"""Game rules. No ids, storage, JSON or HTTP here."""

import secrets
from collections import Counter
from dataclasses import dataclass

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8
IN_PROGRESS, WON, LOST = "in_progress", "won", "lost"


class InvalidGuess(ValueError):
    """str(e) is the message shown to the player."""


class GameOver(Exception):
    """str(e) is the message shown to the player."""


@dataclass(frozen=True)
class Feedback:
    exact: int
    partial: int


@dataclass(frozen=True)
class Turn:
    guess: tuple  # lower-case colour names
    feedback: Feedback


def score(secret, guess) -> Feedback:
    exact = sum(s == g for s, g in zip(secret, guess))
    # Colours in common, ignoring position; each peg counts at most once.
    common = sum((Counter(secret) & Counter(guess)).values())
    return Feedback(exact=exact, partial=common - exact)


def parse_guess(value) -> tuple:
    """Check a value decoded from JSON and return lower-case colour names."""
    if not isinstance(value, list) or len(value) != CODE_LENGTH:
        raise InvalidGuess(f"Pick exactly {CODE_LENGTH} colours.")
    # isascii() stops look-alikes such as the Kelvin sign lowering to "k".
    if not all(
        isinstance(c, str) and c.isascii() and c.lower() in COLOURS
        for c in value
    ):
        names = ", ".join(COLOURS[:-1]) + " or " + COLOURS[-1]
        raise InvalidGuess(f"Use only {names}.")
    return tuple(c.lower() for c in value)


def random_secret() -> tuple:
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))


class Game:
    def __init__(self, secret, max_guesses=MAX_GUESSES):
        self.secret = tuple(secret)
        self.max_guesses = max_guesses
        self.turns = []  # of Turn, oldest first

    @property
    def status(self) -> str:
        if self.turns and self.turns[-1].feedback.exact == len(self.secret):
            return WON
        if self.guesses_left <= 0:
            return LOST
        return IN_PROGRESS

    @property
    def guesses_left(self) -> int:
        return self.max_guesses - len(self.turns)

    def guess(self, value) -> Feedback:
        if self.status != IN_PROGRESS:
            raise GameOver("This game is finished. Start a new one to play again.")
        guess = parse_guess(value)
        feedback = score(self.secret, guess)
        self.turns.append(Turn(guess, feedback))
        return feedback
