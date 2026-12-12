"""One duel: joining, secrets, turns, the result and what is visible."""

import threading
from dataclasses import dataclass
from typing import Optional

from codeduel import rules
from codeduel.game import Turn
from codeduel.rules import CODE_LENGTH, MAX_GUESSES

WAITING, SETUP, IN_PROGRESS, FINISHED = "waiting", "setup", "in_progress", "finished"


class DuelConflict(Exception):
    """An action the duel does not allow now. The message is fit to return to a client."""


@dataclass(frozen=True)
class PlayerView:
    id: str
    name: str
    secret_set: bool
    turns: tuple  # of Turn: this player's own guesses, oldest first
    secret: Optional[tuple]  # None until the duel is finished


@dataclass(frozen=True)
class DuelSnapshot:
    """A duel at one moment. It does not change when the duel moves on."""

    id: str
    status: str
    players: tuple  # of PlayerView, host first; one while waiting
    turn: Optional[str]  # player id; None unless in progress
    winner: Optional[str]  # player id; None unless finished with a winner
    draw: bool  # True only if finished as a draw
    max_guesses: int

    def player(self, player_id) -> PlayerView:
        """Return the view of a player who is in the duel, or raise KeyError."""
        for view in self.players:
            if view.id == player_id:
                return view
        raise KeyError(player_id)

    def guesses_left(self, player_id) -> int:
        return self.max_guesses - len(self.player(player_id).turns)


class Duel:
    """A duel between a host and a joiner. Safe to use from several threads."""

    def __init__(self, duel_id, host, max_guesses=MAX_GUESSES):
        self._id = duel_id
        self._max_guesses = max_guesses
        self._players = [host]  # host first, then the joiner
        self._secrets = {}  # by player id
        self._turns = {host.id: []}  # by player id
        self._status = WAITING
        self._turn = None
        self._winner = None
        self._draw = False
        self._lock = threading.Lock()

    def has_player(self, player_id) -> bool:
        with self._lock:
            return any(player.id == player_id for player in self._players)

    def join(self, player) -> DuelSnapshot:
        with self._lock:
            if player.id == self._players[0].id:
                raise DuelConflict("you cannot join your own duel")
            if self._status != WAITING:
                raise DuelConflict("this duel is not waiting for a player")
            self._players.append(player)
            self._turns[player.id] = []
            self._status = SETUP
            return self._build_snapshot()

    def set_secret(self, player_id, code) -> DuelSnapshot:
        """Lock in an already validated secret, or raise DuelConflict."""
        with self._lock:
            if self._status == WAITING:
                raise DuelConflict("wait for another player to join")
            if player_id in self._secrets:
                raise DuelConflict("your secret is already set")
            if self._status != SETUP:
                raise DuelConflict("secrets can no longer be set")
            self._secrets[player_id] = tuple(code)
            if len(self._secrets) == len(self._players):
                self._status = IN_PROGRESS
                self._turn = self._players[1].id  # the joiner guesses first
            return self._build_snapshot()

    def guess(self, player_id, colours) -> DuelSnapshot:
        """Play an already validated guess, or raise DuelConflict."""
        with self._lock:
            if self._status != IN_PROGRESS:
                raise DuelConflict("this duel is not in progress")
            if player_id != self._turn:
                raise DuelConflict("it is not your turn")
            host, joiner = self._players
            opponent = joiner if player_id == host.id else host
            guess = tuple(colours)
            feedback = rules.score(self._secrets[opponent.id], guess)
            self._turns[player_id].append(Turn(guess, feedback))
            if player_id == joiner.id:
                self._turn = host.id
            else:
                self._end_round()
            return self._build_snapshot()

    def snapshot(self) -> DuelSnapshot:
        with self._lock:
            return self._build_snapshot()

    def _end_round(self):
        # The caller must hold self._lock. Both players have had the same number of guesses.
        host, joiner = self._players
        cracked = [player.id for player in self._players if self._has_cracked(player.id)]
        if not cracked and len(self._turns[host.id]) < self._max_guesses:
            self._turn = joiner.id
            return
        self._status = FINISHED
        self._turn = None
        if len(cracked) == 1:
            self._winner = cracked[0]
        else:
            self._draw = True

    def _has_cracked(self, player_id) -> bool:
        # A player cannot guess again once the round they cracked the code in is over.
        turns = self._turns[player_id]
        return bool(turns) and turns[-1].feedback.exact == CODE_LENGTH

    def _build_snapshot(self) -> DuelSnapshot:
        # The caller must hold self._lock.
        reveal = self._status == FINISHED
        return DuelSnapshot(
            id=self._id,
            status=self._status,
            players=tuple(
                PlayerView(
                    id=player.id,
                    name=player.name,
                    secret_set=player.id in self._secrets,
                    turns=tuple(self._turns[player.id]),
                    secret=self._secrets[player.id] if reveal else None,
                )
                for player in self._players
            ),
            turn=self._turn,
            winner=self._winner,
            draw=self._draw,
            max_guesses=self._max_guesses,
        )
