"""Duels in memory, and the lock that guards them."""

import threading
import uuid
from contextlib import contextmanager

from .duel import Duel
from .players import Player


class DuelNotFound(Exception):
    """There is no duel with this id."""


class DuelStore:
    def __init__(self):
        self._duels = {}  # never removed, oldest first
        self._lock = threading.Lock()

    def create(self, host: Player) -> str:
        """Open a duel for this host and return its id."""
        duel = Duel(uuid.uuid4().hex, host)
        with self._lock:
            self._duels[duel.id] = duel
        return duel.id

    @contextmanager
    def open(self, duel_id: str):
        """Yield the duel, holding the lock until the block ends."""
        with self._lock:
            duel = self._duels.get(duel_id)
            if duel is None:
                raise DuelNotFound(duel_id)
            yield duel

    def waiting(self) -> list:
        """(duel id, host) for each duel waiting for a second player."""
        with self._lock:
            return [
                (duel.id, duel.host)
                for duel in self._duels.values()
                if duel.status == "waiting"
            ]
