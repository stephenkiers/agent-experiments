"""The rules of the code itself: colours, secrets, guess checking and feedback."""

import random
from collections import Counter

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8


class InvalidGuess(ValueError):
    pass


def new_secret(rng=random.SystemRandom()):
    return [rng.choice(COLOURS) for _ in range(CODE_LENGTH)]


def parse_guess(raw):
    """Return the guess as canonical colour names, or raise InvalidGuess.

    Letter case and surrounding whitespace are ignored.
    """
    if not isinstance(raw, list) or len(raw) != CODE_LENGTH:
        raise InvalidGuess(f"guess must be a list of {CODE_LENGTH} colours")
    guess = []
    for item in raw:
        colour = item.strip().lower() if isinstance(item, str) else None
        if colour not in COLOURS:
            raise InvalidGuess(f"each colour must be one of: {', '.join(COLOURS)}")
        guess.append(colour)
    return guess


def score(secret, guess):
    """Return (exact, partial). Each secret peg earns at most one feedback peg."""
    exact = sum(s == g for s, g in zip(secret, guess))
    same_colour = sum((Counter(secret) & Counter(guess)).values())
    return exact, same_colour - exact
