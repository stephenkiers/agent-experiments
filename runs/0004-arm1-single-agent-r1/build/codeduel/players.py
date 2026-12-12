"""Player identities for this session. No accounts or passwords."""

import secrets
import threading
import uuid
from typing import NamedTuple

MAX_NAME_LENGTH = 20


class InvalidName(ValueError):
    pass


class Player(NamedTuple):
    id: str
    name: str


class Players:
    def __init__(self):
        self._by_token = {}
        self._lock = threading.Lock()

    def register(self, name):
        """Return (player, token). Names need not be unique."""
        name = name.strip() if isinstance(name, str) else ""
        if not 1 <= len(name) <= MAX_NAME_LENGTH:
            raise InvalidName(f"Pick a name with 1 to {MAX_NAME_LENGTH} letters.")
        player = Player(uuid.uuid4().hex, name)
        token = secrets.token_urlsafe(24)
        with self._lock:
            self._by_token[token] = player
        return player, token

    def find(self, token):
        """Return the player holding this token, or None."""
        with self._lock:
            return self._by_token.get(token)
