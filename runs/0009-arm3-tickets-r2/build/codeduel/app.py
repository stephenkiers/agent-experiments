"""The stores, shared by all requests."""

from dataclasses import dataclass, field

from codeduel.duel_store import DuelStore
from codeduel.players import PlayerStore
from codeduel.store import GameStore


@dataclass
class App:
    games: GameStore = field(default_factory=GameStore)
    players: PlayerStore = field(default_factory=PlayerStore)
    duels: DuelStore = field(default_factory=DuelStore)
