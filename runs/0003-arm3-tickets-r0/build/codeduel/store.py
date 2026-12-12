"""Games in memory, and the lock that guards them."""

import threading
import uuid
from contextlib import contextmanager

from . import rules
from .game import Game


class GameNotFound(Exception):
    """There is no game with this id."""


class GameStore:
    def __init__(self, new_secret=rules.new_secret):
        self._new_secret = new_secret
        self._games = {}  # never removed
        self._lock = threading.Lock()

    def create(self) -> Game:
        game = Game(uuid.uuid4().hex, self._new_secret())
        with self._lock:
            self._games[game.id] = game
        return game

    @contextmanager
    def open(self, game_id: str):
        """Yield the game, holding the lock until the block ends."""
        with self._lock:
            game = self._games.get(game_id)
            if game is None:
                raise GameNotFound(game_id)
            yield game
