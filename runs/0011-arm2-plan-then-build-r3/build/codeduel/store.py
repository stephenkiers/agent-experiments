"""Games, players and duels held in memory."""

import threading
import uuid
from contextlib import contextmanager

from . import rules
from .duel import Duel
from .game import Game
from .players import new_player


class UnknownGame(KeyError):
    pass


class UnknownDuel(KeyError):
    pass


class _Table:
    """Items by id, behind one lock."""

    def __init__(self, unknown):
        self._items = {}
        self._lock = threading.Lock()
        self._unknown = unknown

    def add(self, item):
        with self._lock:
            self._items[item.id] = item
        return item

    @contextmanager
    def locked(self, item_id):
        """Yield an item while no one else can read or change any item."""
        with self._lock:
            try:
                item = self._items[item_id]
            except KeyError:
                raise self._unknown(item_id) from None
            yield item


class GameStore(_Table):
    def __init__(self):
        super().__init__(UnknownGame)

    def create(self):
        """Make a new game. Use locked() to read or change it afterwards."""
        return self.add(Game(uuid.uuid4().hex, rules.new_secret(), rules.MAX_GUESSES))


class DuelStore(_Table):
    def __init__(self):
        super().__init__(UnknownDuel)

    def create(self, host):
        """Open a new duel. Use locked() to read or change it afterwards."""
        return self.add(Duel(uuid.uuid4().hex, host, rules.MAX_GUESSES))

    def waiting(self):
        """(duel id, host) for each duel nobody has joined, oldest first."""
        with self._lock:
            return [(duel.id, duel.host) for duel in self._items.values()
                    if duel.guest is None]


class PlayerStore:
    def __init__(self):
        self._by_token = {}
        self._lock = threading.Lock()

    def create(self, name):
        player = new_player(name)
        with self._lock:
            self._by_token[player.token] = player
        return player

    def by_token(self, token):
        """The player with this token, or None."""
        with self._lock:
            return self._by_token.get(token)
