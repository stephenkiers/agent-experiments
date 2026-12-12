"""Pure game rules: colours, secrets, guess validation and scoring."""

import secrets
from collections import Counter, namedtuple

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8


class InvalidGuess(ValueError):
    """A guess that cannot be played. The message is shown to the child."""


Feedback = namedtuple("Feedback", "exact partial")


def new_secret() -> tuple:
    """Pick a random code. Colours can repeat."""
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))


def parse_guess(value: object) -> tuple:
    """Return the guess as a tuple of lower-case colours, or raise InvalidGuess."""
    if not isinstance(value, list) or len(value) != CODE_LENGTH:
        raise InvalidGuess(f"Pick exactly {CODE_LENGTH} colours.")
    # isascii() stops look-alike letters such as the Kelvin sign lower-casing
    # into a real colour name.
    guess = tuple(
        item.lower() if isinstance(item, str) and item.isascii() else None
        for item in value
    )
    if any(colour not in COLOURS for colour in guess):
        raise InvalidGuess(f"Use only these colours: {', '.join(COLOURS)}.")
    return guess


def score(secret, guess) -> Feedback:
    """Count exact and partial pegs. Each peg counts at most once."""
    exact = sum(s == g for s, g in zip(secret, guess))
    shared = sum((Counter(secret) & Counter(guess)).values())
    return Feedback(exact, shared - exact)
