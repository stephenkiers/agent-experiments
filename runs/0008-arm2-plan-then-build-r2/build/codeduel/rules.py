"""The rules of the game: constants, guess validation and scoring."""

import secrets
from collections import Counter

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8


class InvalidGuess(ValueError):
    """A guess that breaks the rules. The message is shown to the player."""


def parse_guess(value, label="A guess"):
    """Return the guess as a tuple of lower-case colours, or raise InvalidGuess."""
    if not isinstance(value, list) or len(value) != CODE_LENGTH:
        raise InvalidGuess(f"{label} needs exactly {CODE_LENGTH} colours.")
    guess = tuple(peg.lower() if isinstance(peg, str) else None for peg in value)
    if any(peg not in COLOURS for peg in guess):
        raise InvalidGuess(f"Please use only these colours: {', '.join(COLOURS)}.")
    return guess


def score(secret, guess):
    """Return (exact, partial) for a guess against a secret of the same length."""
    exact = sum(s == g for s, g in zip(secret, guess))
    # Colours in common, counting each peg at most once.
    shared = sum((Counter(secret) & Counter(guess)).values())
    return exact, shared - exact


def new_secret():
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))
