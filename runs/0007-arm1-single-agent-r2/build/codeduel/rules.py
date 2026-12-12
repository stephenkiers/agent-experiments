"""The rules of code breaking. No game state and no HTTP here."""

import secrets
from collections import Counter

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4


class InvalidGuess(ValueError):
    """The message is shown to children, so keep it simple and friendly."""


def new_secret():
    """A random code. Colours may repeat."""
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))


def parse_guess(raw):
    """Check a guess from a player and return it as lower-case colour names."""
    if not isinstance(raw, list) or len(raw) != CODE_LENGTH:
        raise InvalidGuess(f"Pick exactly {CODE_LENGTH} colours.")
    guess = tuple(c.strip().lower() if isinstance(c, str) else None for c in raw)
    if any(c not in COLOURS for c in guess):
        raise InvalidGuess(f"Use only these colours: {', '.join(COLOURS)}.")
    return guess


def score(secret, guess):
    """Return (exact, partial). Each peg is counted at most once."""
    exact = sum(s == g for s, g in zip(secret, guess))
    same_colour = sum((Counter(secret) & Counter(guess)).values())
    return exact, same_colour - exact
