"""Players and their names."""

import secrets
import unicodedata
import uuid
from dataclasses import dataclass, field

MAX_NAME_LENGTH = 20


class InvalidName(ValueError):
    """The name cannot be used. The message is safe to show to a child."""


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    token: str = field(repr=False)


def new_player(name):
    return Player(uuid.uuid4().hex, name, secrets.token_urlsafe(32))


def parse_name(value):
    """Turn a decoded JSON value into a name without spaces at the ends."""
    if not isinstance(value, str):
        raise InvalidName("Please type your name.")
    # Control characters and unpaired surrogates.
    if any(unicodedata.category(char) in ("Cc", "Cs") for char in value):
        raise InvalidName("Your name has a character we can't use.")
    name = value.strip()
    if not name:
        raise InvalidName("Please type your name.")
    if len(name) > MAX_NAME_LENGTH:
        raise InvalidName(f"Your name can have up to {MAX_NAME_LENGTH} letters.")
    return name
