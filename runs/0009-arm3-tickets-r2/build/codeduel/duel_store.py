"""All duels, by id, kept in memory until the process ends."""

import threading
import uuid
from typing import Optional

from codeduel.duel import WAITING, Duel


class DuelStore:
    def __init__(self):
        self._duels = {}  # in order of creation
        self._lock = threading.Lock()

    def create(self, host) -> Duel:
        duel_id = uuid.uuid4().hex
        duel = Duel(duel_id, host)
        with self._lock:
            self._duels[duel_id] = duel
        return duel

    def get(self, duel_id) -> Optional[Duel]:
        """Return the duel, or None if the id is unknown."""
        with self._lock:
            return self._duels.get(duel_id)

    def waiting(self) -> list:
        """Return a snapshot of each waiting duel, oldest first."""
        with self._lock:
            duels = list(self._duels.values())
        snapshots = (duel.snapshot() for duel in duels)
        return [snapshot for snapshot in snapshots if snapshot.status == WAITING]
