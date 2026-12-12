"""Pure game rules: colours, guess checking and scoring. No state, no HTTP."""

import secrets
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Difficulty:
    """Everything that differs between one kind of game and another."""

    name: str
    colours: tuple
    code_length: int
    max_guesses: int  # per player


NORMAL = Difficulty(
    "normal", ("red", "blue", "green", "yellow", "orange", "purple"), 4, 8)
HARD = Difficulty("hard", NORMAL.colours + ("pink", "white"), 5, 10)
DIFFICULTIES = {d.name: d for d in (NORMAL, HARD)}


class InvalidCode(ValueError):
    """The message is shown to the player, so keep it child-friendly."""


class InvalidDifficulty(ValueError):
    """The message is shown to the player."""


def parse_difficulty(value):
    """Return the Difficulty with this exact name, or raise InvalidDifficulty."""
    if isinstance(value, str) and value in DIFFICULTIES:
        return DIFFICULTIES[value]
    raise InvalidDifficulty(f"Pick a difficulty: {' or '.join(DIFFICULTIES)}.")


def new_secret(difficulty):
    return tuple(secrets.choice(difficulty.colours)
                 for _ in range(difficulty.code_length))


def parse_code(value, what, difficulty):
    """Return the code as a tuple of lower-case colours, or raise InvalidCode.

    `what` names the code in the message, such as "guess".
    """
    if not isinstance(value, list) or len(value) != difficulty.code_length:
        raise InvalidCode(
            f"Pick {difficulty.code_length} colours for your {what}.")
    code = tuple(c.lower() if isinstance(c, str) else None for c in value)
    if any(c not in difficulty.colours for c in code):
        raise InvalidCode(
            f"Use only these colours: {', '.join(difficulty.colours)}.")
    return code


def parse_guess(value, difficulty):
    return parse_code(value, "guess", difficulty)


def score(secret, guess):
    """Return (exact, partial). Each secret peg is counted at most once."""
    exact = sum(s == g for s, g in zip(secret, guess))
    # Colours in common, wherever they are.
    common = sum((Counter(secret) & Counter(guess)).values())
    return exact, common - exact
