"""Games, players and duels, kept in memory."""

import secrets
import threading
import uuid

from . import rules
from .duel import WAITING, Duel
from .game import Game
from .player import Player, parse_name


class UnknownGame(KeyError):
    """No game has this id."""


class GameStore:
    def __init__(self):
        self._games = {}
        self._lock = threading.Lock()

    def create(self):
        game = Game(uuid.uuid4().hex, rules.new_secret())
        with self._lock:
            self._games[game.id] = game
        return game

    def get(self, game_id):
        with self._lock:
            try:
                return self._games[game_id]
            except KeyError:
                raise UnknownGame(game_id) from None


class Unauthorized(Exception):
    """The token is missing or not known."""


class UnknownDuel(KeyError):
    """No duel has this id."""


class PlayerStore:
    def __init__(self):
        self._by_token = {}
        self._lock = threading.Lock()

    def register(self, name):
        """Return (player, token). Raises player.InvalidName."""
        player = Player(uuid.uuid4().hex, parse_name(name))
        # Everyone can see the id, so the token must be a separate secret.
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._by_token[token] = player
        return player, token

    def by_token(self, token):
        with self._lock:
            try:
                return self._by_token[token]
            except KeyError:
                raise Unauthorized() from None


class DuelStore:
    def __init__(self):
        self._duels = {}
        self._lock = threading.Lock()

    def create(self, host):
        duel = Duel(uuid.uuid4().hex, host)
        with self._lock:
            self._duels[duel.id] = duel
        return duel

    def get(self, duel_id):
        with self._lock:
            try:
                return self._duels[duel_id]
            except KeyError:
                raise UnknownDuel(duel_id) from None

    def waiting(self):
        """Snapshots of the duels waiting for a second player, oldest first."""
        with self._lock:
            duels = list(self._duels.values())
        # The store lock is released first, so two locks are never held at once.
        states = (duel.state() for duel in duels)
        return [state for state in states if state.status == WAITING]


class Stores:
    def __init__(self):
        self.games = GameStore()
        self.players = PlayerStore()
        self.duels = DuelStore()
