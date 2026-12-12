"""Player identities for a session. No accounts or passwords: a name gets an id and a bearer token."""

import secrets
import threading
import uuid
from dataclasses import dataclass

from .errors import BadRequest, Unauthorized

NAME_MAX_LENGTH = 20


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    token: str


def validate_name(value):
    """Return the trimmed name, or raise BadRequest if it is not 1 to 20 characters."""
    if not isinstance(value, str):
        raise BadRequest("name must be text")
    name = value.strip()
    if not 1 <= len(name) <= NAME_MAX_LENGTH:
        raise BadRequest(f"name must be 1 to {NAME_MAX_LENGTH} characters")
    return name


class PlayerStore:
    """Holds players in memory, looked up by bearer token. Guarded by a lock for threaded requests."""

    def __init__(self):
        self._by_token = {}
        self._lock = threading.Lock()

    def create(self, name):
        player = Player(
            id=uuid.uuid4().hex,
            name=validate_name(name),
            token=secrets.token_urlsafe(32),
        )
        with self._lock:
            self._by_token[player.token] = player
        return player

    def authenticate(self, token):
        """Return the player for a bearer token, or raise Unauthorized."""
        with self._lock:
            player = self._by_token.get(token) if token else None
        if player is None:
            raise Unauthorized("missing or unknown token")
        return player
