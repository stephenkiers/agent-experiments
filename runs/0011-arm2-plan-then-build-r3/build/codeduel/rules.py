"""The rules of the game, as pure functions."""

import secrets
from collections import Counter

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8


class InvalidGuess(ValueError):
    """A guess or secret code cannot be used. The message is safe to show to a child."""


def new_secret():
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))


def parse_guess(value):
    """Turn a decoded JSON value into a tuple of lower-case colours."""
    return parse_code(value, "guess")


def parse_code(value, noun):
    """Like parse_guess, for any code. The noun names it in error messages."""
    if not isinstance(value, list):
        raise InvalidGuess(f"Your {noun} must be a list of colours.")
    if len(value) != CODE_LENGTH:
        raise InvalidGuess(f"Your {noun} must have {CODE_LENGTH} colours.")
    code = tuple(item.lower() if isinstance(item, str) else None for item in value)
    if any(colour not in COLOURS for colour in code):
        raise InvalidGuess("Please only use these colours: " + ", ".join(COLOURS) + ".")
    return code


def score(secret, guess):
    """Return (exact, partial) for a guess."""
    exact = sum(s == g for s, g in zip(secret, guess))
    # Counter intersection keeps the smaller count of each colour.
    shared = sum((Counter(secret) & Counter(guess)).values())
    return exact, shared - exact
