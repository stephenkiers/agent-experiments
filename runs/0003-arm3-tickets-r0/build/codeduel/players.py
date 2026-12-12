"""Player identity for one run of the server: names and tokens."""

import secrets
import threading
import unicodedata
import uuid
from collections import namedtuple

MAX_NAME_LENGTH = 20

Player = namedtuple("Player", "id name")


class InvalidName(ValueError):
    """A name that cannot be used. The message is shown to the child."""


def parse_name(value: object) -> str:
    """Return the name without surrounding spaces, or raise InvalidName."""
    name = value.strip() if isinstance(value, str) else ""
    # Format characters are allowed, because U+200D joins some emoji. They do
    # not count as visible, so a name cannot be made of them alone.
    if (
        not 1 <= len(name) <= MAX_NAME_LENGTH
        or any(unicodedata.category(char) in ("Cc", "Cs") for char in name)
        or not any(char.isprintable() and not char.isspace() for char in name)
    ):
        raise InvalidName(f"Pick a name with 1 to {MAX_NAME_LENGTH} characters.")
    return name


class PlayerStore:
    def __init__(self):
        self._players = {}  # token -> Player, never removed
        self._lock = threading.Lock()

    def register(self, raw_name: object) -> tuple:
        """Create a player. Return (player, token)."""
        player = Player(uuid.uuid4().hex, parse_name(raw_name))
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._players[token] = player
        return player, token

    def find(self, token: str):
        """Return the player who holds this token, or None."""
        with self._lock:
            return self._players.get(token)
