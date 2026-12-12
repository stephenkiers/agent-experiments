"""The rules of the game. Pure functions: no state and no HTTP."""

import secrets
from collections import Counter

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8


class InvalidCode(ValueError):
    """A guess or secret code that breaks the rules. The message is shown to the player."""


def new_secret():
    return [secrets.choice(COLOURS) for _ in range(CODE_LENGTH)]


def parse_code(raw):
    """Check a code from a player and return it in lower case."""
    if not isinstance(raw, list) or len(raw) != CODE_LENGTH:
        raise InvalidCode(f"Pick {CODE_LENGTH} colours.")
    code = [peg.lower() if isinstance(peg, str) else None for peg in raw]
    if any(peg not in COLOURS for peg in code):
        raise InvalidCode(f"Use only these colours: {', '.join(COLOURS)}.")
    return code


def score(secret, guess):
    """Return the number of exact and partial pegs for a guess."""
    exact = sum(s == g for s, g in zip(secret, guess))
    # Each secret peg can match only one guess peg.
    shared = sum((Counter(secret) & Counter(guess)).values())
    return {"exact": exact, "partial": shared - exact}
