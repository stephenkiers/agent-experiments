"""The rules of the game. Pure functions, no state."""

import secrets
from collections import Counter

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8


class InvalidGuess(ValueError):
    """The guess is not a valid code."""


def parse_code(value, what="guess"):
    """Turn untrusted input into a tuple of lower case colours."""
    if not isinstance(value, list) or len(value) != CODE_LENGTH:
        raise InvalidGuess(f"a {what} must be a list of {CODE_LENGTH} colours")
    code = []
    for item in value:
        colour = item.lower() if isinstance(item, str) else None
        if colour not in COLOURS:
            raise InvalidGuess("each colour must be one of: " + ", ".join(COLOURS))
        code.append(colour)
    return tuple(code)


def score(secret, guess):
    """Return (exact, partial) for a guess against a secret."""
    exact = sum(s == g for s, g in zip(secret, guess))
    shared = sum((Counter(secret) & Counter(guess)).values())
    return exact, shared - exact


def generate_secret():
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))
