"""All games, kept in memory. Safe to use from many threads."""

import threading
import uuid
from contextlib import contextmanager

from . import rules
from .game import Game


class UnknownGame(KeyError):
    """There is no game with this id."""


class GameStore:
    def __init__(self, secret_factory=rules.generate_secret):
        self._secret_factory = secret_factory
        self._games = {}
        self._lock = threading.Lock()

    def create(self):
        game = Game(uuid.uuid4().hex, self._secret_factory())
        with self._lock:
            self._games[game.id] = game
        return game

    @contextmanager
    def locked(self, game_id):
        """Yield the game. All reads and writes of a game go through here."""
        with self._lock:
            game = self._games.get(game_id)
            if game is None:
                raise UnknownGame(game_id)
            yield game
