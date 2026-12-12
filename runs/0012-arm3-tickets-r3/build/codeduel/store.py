"""Games, players and duels in memory, safe to use from many threads."""
import secrets
import threading
import uuid
from contextlib import contextmanager

from . import rules
from .duel import WAITING, Duel
from .game import Game
from .players import Player


class GameStore:
    def __init__(self, secret_factory=rules.random_secret):
        self._secret_factory = secret_factory
        self._games = {}
        self._lock = threading.Lock()

    def create(self):
        game = Game(uuid.uuid4().hex, self._secret_factory())
        with self._lock:
            self._games[game.id] = game
        return game

    @contextmanager
    def open(self, game_id):
        """Yield the game, or None, holding the lock for the whole block.

        The lock is not re-entrant: do not call the store inside the block.
        """
        with self._lock:
            yield self._games.get(game_id)


class PlayerStore:
    def __init__(self):
        self._players = {}  # by token
        self._lock = threading.Lock()

    def create(self, name):
        """Return (Player, token). The name must already be valid."""
        player = Player(uuid.uuid4().hex, name)
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._players[token] = player
        return player, token

    def find(self, token):
        """The token's Player, or None."""
        with self._lock:
            return self._players.get(token)


class DuelStore:
    """One lock covers every duel, so check, change and reply are one step.

    The lock is not re-entrant: do not call the store inside a with block.
    """

    def __init__(self):
        self._duels = {}  # in the order they were created
        self._lock = threading.Lock()

    @contextmanager
    def create(self, host):
        """Store a new duel and yield it, holding the lock."""
        duel = Duel(uuid.uuid4().hex, host)
        with self._lock:
            self._duels[duel.id] = duel
            yield duel

    @contextmanager
    def open(self, duel_id):
        """Yield the duel, or None, holding the lock for the whole block."""
        with self._lock:
            yield self._duels.get(duel_id)

    def waiting(self):
        """[(duel_id, host Player)] for waiting duels, oldest first."""
        with self._lock:
            return [(duel.id, duel.seats[0].player)
                    for duel in self._duels.values()
                    if duel.status == WAITING]
