"""All duels in memory, locking, and what may be shown. No JSON or HTTP here."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass

from .duel import FINISHED, WAITING, Duel
from .players import Player


class UnknownDuel(Exception):
    """str(e) is shown to the player."""


@dataclass(frozen=True)
class PlayerState:
    player: Player
    secret_set: bool
    turns: tuple  # of game.Turn
    guesses_left: int


@dataclass(frozen=True)
class DuelState:
    id: str
    status: str
    players: tuple  # of PlayerState, host first
    turn: str | None  # player id
    winner: str | None  # player id
    draw: bool
    max_guesses: int
    secrets: dict | None  # {player id: tuple}; None until finished


class DuelRegistry:
    def __init__(self):
        self._duels = {}  # id -> Duel, oldest first, kept until the process ends
        self._players = {}  # player id -> Player, for the names in snapshots
        self._lock = threading.Lock()

    def create(self, player) -> DuelState:
        with self._lock:
            duel_id = uuid.uuid4().hex
            duel = self._duels[duel_id] = Duel(player.id)
            self._players[player.id] = player
            return self._snapshot(duel_id, duel)

    def lobby(self) -> list:
        """Return (duel id, host Player) for each waiting duel, oldest first."""
        with self._lock:
            return [
                (duel_id, self._players[duel.player_ids[0]])
                for duel_id, duel in self._duels.items()
                if duel.status == WAITING
            ]

    def join(self, duel_id, player) -> DuelState:
        with self._lock:
            duel = self._find(duel_id)
            duel.join(player.id)
            self._players[player.id] = player
            return self._snapshot(duel_id, duel)

    def get(self, duel_id, player) -> DuelState:
        with self._lock:
            duel = self._find(duel_id)
            duel.check_player(player.id)
            return self._snapshot(duel_id, duel)

    def set_secret(self, duel_id, player, value) -> DuelState:
        with self._lock:
            duel = self._find(duel_id)
            duel.set_secret(player.id, value)
            return self._snapshot(duel_id, duel)

    def guess(self, duel_id, player, value) -> tuple:
        """Return (Feedback, DuelState)."""
        with self._lock:
            duel = self._find(duel_id)
            feedback = duel.guess(player.id, value)
            return feedback, self._snapshot(duel_id, duel)

    # The methods below expect the lock to be held.

    def _find(self, duel_id) -> Duel:
        try:
            return self._duels[duel_id]
        except KeyError:
            raise UnknownDuel("We can't find that duel.") from None

    def _snapshot(self, duel_id, duel) -> DuelState:
        status = duel.status
        secrets = None
        # The only place a secret leaves the registry.
        if status == FINISHED:
            secrets = {p: duel.secret(p) for p in duel.player_ids}
        return DuelState(
            id=duel_id,
            status=status,
            players=tuple(
                PlayerState(
                    player=self._players[p],
                    secret_set=duel.has_secret(p),
                    turns=duel.turns(p),
                    guesses_left=duel.guesses_left(p),
                )
                for p in duel.player_ids
            ),
            turn=duel.turn,
            winner=duel.winner,
            draw=duel.draw,
            max_guesses=duel.max_guesses,
            secrets=secrets,
        )
