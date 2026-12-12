"""Player names, identities and tokens, kept in memory until the process ends."""

import secrets
import threading
import unicodedata
import uuid
from dataclasses import dataclass
from typing import Optional

MAX_NAME_LENGTH = 20


class InvalidName(ValueError):
    """A name that cannot be used. The message is fit to return to a client."""


@dataclass(frozen=True)
class Player:
    id: str  # public
    name: str


def parse_name(value) -> str:
    """Return the name without surrounding spaces, or raise InvalidName."""
    if not isinstance(value, str):
        raise InvalidName("name must be a string")
    name = value.strip()
    if not 1 <= len(name) <= MAX_NAME_LENGTH:
        raise InvalidName(f"name must be 1 to {MAX_NAME_LENGTH} characters")
    categories = [unicodedata.category(character) for character in name]
    if any(category in ("Cc", "Cs", "Zl", "Zp") for category in categories):
        raise InvalidName("name must not contain line breaks or control characters")
    if all(category.startswith(("C", "Z")) for category in categories):
        raise InvalidName("name must contain a visible character")
    return name


class PlayerStore:
    """All players, by token. Safe to use from several threads."""

    def __init__(self):
        self._players = {}
        self._lock = threading.Lock()

    def register(self, name) -> tuple:
        """Add a player with an already parsed name. Return (Player, token)."""
        player = Player(uuid.uuid4().hex, name)
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._players[token] = player
        return player, token

    def by_token(self, token) -> Optional[Player]:
        """Return the player, or None if the token is unknown."""
        with self._lock:
            return self._players.get(token)
