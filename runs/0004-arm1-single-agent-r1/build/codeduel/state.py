"""Everything the server remembers while it runs."""

from .players import Players
from .store import Store


class State:
    def __init__(self):
        self.games = Store("We could not find that game.")  # practice
        self.duels = Store("We could not find that duel.")
        self.players = Players()
