"""A player and the rules for names."""

from dataclasses import dataclass

MAX_NAME_LENGTH = 20


class InvalidName(ValueError):
    """A name that breaks the rules. The message is shown to the player."""


@dataclass(frozen=True)
class Player:
    """What everyone may know about a player. The token is not part of it."""

    id: str
    name: str


def parse_name(value):
    """Return the name without surrounding spaces, or raise InvalidName."""
    name = value.strip() if isinstance(value, str) else ""
    if not 1 <= len(name) <= MAX_NAME_LENGTH:
        raise InvalidName(f"Please pick a name of 1 to {MAX_NAME_LENGTH} letters.")
    return name
