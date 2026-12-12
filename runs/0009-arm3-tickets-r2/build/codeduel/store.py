"""All games, by id, kept in memory until the process ends."""

import threading
import uuid
from typing import Optional

from codeduel import rules
from codeduel.game import Game


class GameStore:
    def __init__(self, new_secret=rules.make_secret):
        self._new_secret = new_secret
        self._games = {}
        self._lock = threading.Lock()

    def create(self) -> Game:
        game_id = uuid.uuid4().hex
        game = Game(game_id, self._new_secret())
        with self._lock:
            self._games[game_id] = game
        return game

    def get(self, game_id) -> Optional[Game]:
        """Return the game, or None if the id is unknown."""
        with self._lock:
            return self._games.get(game_id)
