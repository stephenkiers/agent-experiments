"""Pure game rules: colours, secret generation, guess validation and scoring."""

import secrets
from collections import Counter
from typing import NamedTuple

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8


class InvalidGuess(ValueError):
    """A guess that cannot be played. The message is fit to return to a client."""


class Feedback(NamedTuple):
    exact: int
    partial: int


def make_secret() -> tuple:
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))


def parse_guess(value, noun="guess") -> tuple:
    """Return the guess as lower-case colour names, or raise InvalidGuess.

    A secret is validated the same way; noun names the code in the message.
    """
    if not isinstance(value, list) or len(value) != CODE_LENGTH:
        raise InvalidGuess(f"{noun} must be a list of {CODE_LENGTH} colours")
    colours = []
    for item in value:
        if not isinstance(item, str):
            raise InvalidGuess("each colour must be a string")
        colour = item.lower()
        if colour not in COLOURS:
            raise InvalidGuess(f"unknown colour: {item}")
        colours.append(colour)
    return tuple(colours)


def score(secret, guess) -> Feedback:
    exact = sum(s == g for s, g in zip(secret, guess))
    # Counter intersection keeps the smaller count of each colour.
    in_common = sum((Counter(secret) & Counter(guess)).values())
    return Feedback(exact, in_common - exact)
