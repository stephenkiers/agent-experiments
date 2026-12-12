"""Players for this session, kept in memory. There are no accounts or passwords."""

import secrets
import threading
import uuid
from dataclasses import dataclass

MAX_NAME_LENGTH = 20


class InvalidName(ValueError):
    pass


@dataclass(frozen=True)
class Player:
    id: str
    name: str

    def public(self):
        return {"playerId": self.id, "name": self.name}


def parse_name(raw):
    name = raw.strip() if isinstance(raw, str) else ""
    if not 1 <= len(name) <= MAX_NAME_LENGTH:
        raise InvalidName(f"Pick a name with 1 to {MAX_NAME_LENGTH} letters.")
    return name


class PlayerStore:
    """Safe to use from many threads at once. Names need not be unique."""

    def __init__(self):
        self._by_token = {}
        self._lock = threading.Lock()

    def create(self, raw_name):
        """Return the new player and the token that proves who they are."""
        player = Player(uuid.uuid4().hex, parse_name(raw_name))
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._by_token[token] = player
        return player, token

    def find(self, token):
        """Return the player with this token, or None."""
        with self._lock:
            return self._by_token.get(token)
