"""Player identities for this session (in memory for now)."""

import secrets
import threading
import unicodedata
import uuid
from dataclasses import dataclass

MAX_NAME_LENGTH = 20
# Control, formatting and line-breaking characters, and broken text.
HIDDEN_CATEGORIES = {"Cc", "Cf", "Cs", "Zl", "Zp"}


class InvalidName(ValueError):
    """The message is shown to children, so keep it simple and friendly."""


@dataclass(frozen=True)
class Player:
    id: str
    name: str


def parse_name(raw):
    """Check a name and return it without spaces at either end."""
    name = raw.strip() if isinstance(raw, str) else ""
    if not name:
        raise InvalidName("Please type your name.")
    if len(name) > MAX_NAME_LENGTH:
        raise InvalidName(f"Use {MAX_NAME_LENGTH} letters or fewer.")
    if any(unicodedata.category(c) in HIDDEN_CATEGORIES for c in name):
        raise InvalidName("Use only letters and signs you can see.")
    return name


class PlayerStore:
    """Who holds which token. Two players may share a name."""

    def __init__(self):
        self._by_token = {}
        self._lock = threading.Lock()

    def create(self, raw_name):
        player = Player(uuid.uuid4().hex, parse_name(raw_name))
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._by_token[token] = player
        return player, token

    def find(self, token):
        """The player holding this token, or None."""
        with self._lock:
            return self._by_token.get(token)
