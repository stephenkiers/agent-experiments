"""Players and their tokens, kept in memory. Safe to use from many threads."""

import secrets
import threading
import uuid
from dataclasses import dataclass

MAX_NAME_LENGTH = 20


class InvalidName(ValueError):
    """The name cannot be used."""


@dataclass(frozen=True)
class Player:
    """Carries no token, so a player can never leak one into a response."""
    id: str
    name: str


class PlayerStore:
    def __init__(self):
        self._by_token = {}
        self._lock = threading.Lock()

    def register(self, raw_name):
        """Return (player, token) for a new player."""
        name = raw_name.strip() if isinstance(raw_name, str) else ""
        if not 1 <= len(name) <= MAX_NAME_LENGTH:
            raise InvalidName(f"a name must be 1 to {MAX_NAME_LENGTH} characters")
        player = Player(uuid.uuid4().hex, name)
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._by_token[token] = player
        return player, token

    def by_token(self, token):
        with self._lock:
            return self._by_token.get(token)
