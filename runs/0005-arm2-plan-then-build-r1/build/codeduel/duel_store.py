"""All duels, kept in memory. Safe to use from many threads.

One lock covers every duel. Callers build their response while holding it, so a
response describes the duel as their own request left it.
"""

import threading
import uuid
from contextlib import contextmanager

from .duel import WAITING, Duel


class UnknownDuel(KeyError):
    """There is no duel with this id."""


class DuelStore:
    def __init__(self):
        self._duels = {}
        self._lock = threading.Lock()

    @contextmanager
    def create(self, host):
        """Yield a new duel, locked, so nobody can join before it is shown."""
        duel = Duel(uuid.uuid4().hex, host)
        with self._lock:
            self._duels[duel.id] = duel
            yield duel

    @contextmanager
    def locked(self, duel_id):
        """Yield the duel. All reads and writes of a duel go through here."""
        with self._lock:
            duel = self._duels.get(duel_id)
            if duel is None:
                raise UnknownDuel(duel_id)
            yield duel

    def waiting(self):
        """Return (duel id, host) for every duel in the lobby, oldest first."""
        with self._lock:
            return [(duel.id, duel.seats[0].player)
                    for duel in self._duels.values() if duel.status == WAITING]
