"""All games in memory, locking, and what may be shown. No JSON or HTTP here."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass

from .game import IN_PROGRESS, Game, random_secret


class UnknownGame(Exception):
    """str(e) is the message shown to the player."""


@dataclass(frozen=True)
class GameState:
    id: str
    status: str
    max_guesses: int
    guesses_left: int
    turns: tuple  # of Turn
    secret: tuple | None  # None while in progress


class GameRegistry:
    def __init__(self, secret_factory=random_secret):
        self._secret_factory = secret_factory
        self._games = {}  # id -> Game, kept until the process ends
        self._lock = threading.Lock()

    def create(self) -> GameState:
        with self._lock:
            game_id = uuid.uuid4().hex
            game = self._games[game_id] = Game(self._secret_factory())
            return self._snapshot(game_id, game)

    def get(self, game_id) -> GameState:
        with self._lock:
            return self._snapshot(game_id, self._find(game_id))

    def guess(self, game_id, value) -> tuple:
        """Return (Feedback, GameState)."""
        with self._lock:
            game = self._find(game_id)
            feedback = game.guess(value)
            return feedback, self._snapshot(game_id, game)

    # The methods below expect the lock to be held.

    def _find(self, game_id) -> Game:
        try:
            return self._games[game_id]
        except KeyError:
            raise UnknownGame("We can't find that game.") from None

    def _snapshot(self, game_id, game) -> GameState:
        status = game.status
        return GameState(
            id=game_id,
            status=status,
            max_guesses=game.max_guesses,
            guesses_left=game.guesses_left,
            turns=tuple(game.turns),
            secret=None if status == IN_PROGRESS else game.secret,
        )
