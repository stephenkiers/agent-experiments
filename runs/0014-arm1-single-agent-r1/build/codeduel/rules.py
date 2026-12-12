"""The rules of the game: colours, limits, checking and scoring a guess."""

import secrets
from collections import Counter
from dataclasses import dataclass

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")


@dataclass(frozen=True)
class Mode:
    """The limits of one difficulty."""

    name: str
    colours: tuple
    code_length: int
    max_guesses: int


NORMAL = Mode("normal", COLOURS, 4, 8)
HARD = Mode("hard", COLOURS + ("pink", "white"), 5, 10)
MODES = {mode.name: mode for mode in (NORMAL, HARD)}
MAX_HINTS = 2  # per practice game


class InvalidGuess(ValueError):
    """The guess cannot be scored. The message is shown to the player."""


class InvalidDifficulty(ValueError):
    """There is no such difficulty. The message is shown to the player."""


def parse_difficulty(value):
    """Return the Mode with this name."""
    if not isinstance(value, str) or value not in MODES:
        raise InvalidDifficulty(f"Pick a difficulty: {' or '.join(MODES)}.")
    return MODES[value]


def new_secret(mode):
    return [secrets.choice(mode.colours) for _ in range(mode.code_length)]


def parse_guess(value, mode):
    """Return the guess as a list of lower-case colour names."""
    if not isinstance(value, list) or len(value) != mode.code_length:
        raise InvalidGuess(f"Pick exactly {mode.code_length} colours.")
    guess = [peg.lower() if isinstance(peg, str) else None for peg in value]
    if any(peg not in mode.colours for peg in guess):
        raise InvalidGuess(f"Use only these colours: {', '.join(mode.colours)}.")
    return guess


def score(secret, guess):
    """Return (exact, partial). Each peg is counted at most once."""
    exact = sum(s == g for s, g in zip(secret, guess))
    in_common = sum((Counter(secret) & Counter(guess)).values())
    return exact, in_common - exact


def feedback(secret, guess):
    """The score in the shape that is sent to players."""
    exact, partial = score(secret, guess)
    return {"exact": exact, "partial": partial}


def history(guesses):
    """A copy of (guess, feedback) pairs in the shape that is sent to players."""
    return [{"guess": list(guess), "feedback": dict(result)} for guess, result in guesses]
