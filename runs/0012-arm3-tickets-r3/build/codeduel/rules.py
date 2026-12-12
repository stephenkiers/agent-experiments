"""Colours, guess parsing, scoring and secret generation."""
import secrets
from collections import Counter, namedtuple

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8

Feedback = namedtuple("Feedback", "exact partial")


class InvalidGuess(ValueError):
    """A guess that cannot be played. The message is shown to children."""


def parse_guess(raw):
    """Turn any decoded JSON value into a tuple of lower-case colour names."""
    if not isinstance(raw, list) or len(raw) != CODE_LENGTH:
        raise InvalidGuess("Pick exactly %d colours." % CODE_LENGTH)
    guess = []
    for item in raw:
        # The ASCII check stops look-alike letters that lower() would turn
        # into ASCII, such as the Kelvin sign.
        if not (isinstance(item, str) and item.isascii()
                and item.lower() in COLOURS):
            raise InvalidGuess(
                "Use only these colours: %s." % ", ".join(COLOURS))
        guess.append(item.lower())
    return tuple(guess)


def score(secret, guess):
    """Count exact and partial pegs, using each peg at most once."""
    exact = sum(s == g for s, g in zip(secret, guess))
    common = sum((Counter(secret) & Counter(guess)).values())
    return Feedback(exact, common - exact)


def random_secret():
    return tuple(secrets.choice(COLOURS) for _ in range(CODE_LENGTH))
