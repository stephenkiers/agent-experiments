"""Player names, ids and tokens. No duels or HTTP here."""

from __future__ import annotations

import secrets
import threading
import unicodedata
import uuid
from dataclasses import dataclass

MAX_NAME_LENGTH = 20

# Control, surrogate, format, line separator, paragraph separator.
_REFUSED_CATEGORIES = {"Cc", "Cs", "Cf", "Zl", "Zp"}
# Emoji are built from these: the zero width joiner and the tag characters.
_EMOJI_PARTS = {"‍", *map(chr, range(0xE0020, 0xE0080))}


class InvalidName(ValueError):
    """str(e) is shown to the player."""


@dataclass(frozen=True)
class Player:
    id: str
    name: str


def _clean_name(value) -> str:
    """Check a value decoded from JSON and return the name without end spaces."""
    name = value.strip() if isinstance(value, str) else ""
    if not name:
        raise InvalidName("Type a name.")
    if len(name) > MAX_NAME_LENGTH:
        raise InvalidName(f"Use a name of {MAX_NAME_LENGTH} characters or fewer.")
    refused = any(
        unicodedata.category(c) in _REFUSED_CATEGORIES and c not in _EMOJI_PARTS
        for c in name
    )
    # Letters, numbers, punctuation and symbols are the ones you can see.
    visible = any(unicodedata.category(c)[0] in "LNPS" for c in name)
    if refused or not visible:
        raise InvalidName("That name has characters we can't use.")
    return name


class PlayerRegistry:
    def __init__(self):
        self._players = {}  # token -> Player, kept until the process ends
        self._lock = threading.Lock()

    def create(self, name) -> tuple:
        """Return (Player, token)."""
        player = Player(uuid.uuid4().hex, _clean_name(name))
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._players[token] = player
        return player, token

    def authenticate(self, token) -> Player | None:
        with self._lock:
            return self._players.get(token)
