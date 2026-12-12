"""Everything the server remembers."""

from .store import DuelStore, GameStore, PlayerStore


class AppState:
    def __init__(self):
        self.games = GameStore()
        self.players = PlayerStore()
        self.duels = DuelStore()
