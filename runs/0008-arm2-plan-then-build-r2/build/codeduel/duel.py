"""One duel between two players: its state, turns and winner."""

import threading
from dataclasses import dataclass

from . import rules
from .game import Turn

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"


class DuelConflict(Exception):
    """Not allowed right now. The message is shown to the player."""


class NotAPlayer(Exception):
    """The caller is neither the host nor the joiner."""


@dataclass(frozen=True)
class PlayerState:
    id: str
    name: str
    secret: tuple  # None until set. Must not be shown before the duel is finished.
    guesses: tuple


@dataclass(frozen=True)
class DuelState:
    """A snapshot of a duel. It does not change after it is made."""

    id: str
    status: str
    players: tuple  # host first
    turn: str
    winner: str
    draw: bool
    max_guesses: int

    def player(self, player_id):
        return next(p for p in self.players if p.id == player_id)


class Duel:
    def __init__(self, duel_id, host):
        self.id = duel_id
        self._players = [host]  # host first, then the joiner
        self._secrets = {}
        self._guesses = {host.id: []}
        self._status = WAITING
        self._turn = None
        self._winner = None
        self._draw = False
        self._lock = threading.Lock()

    def check_player(self, player_id):
        with self._lock:
            self._check_player(player_id)

    def join(self, player):
        with self._lock:
            if player.id == self._players[0].id:
                raise DuelConflict("You can't join your own duel.")
            if self._status != WAITING:
                raise DuelConflict("Someone else has already joined this duel.")
            self._players.append(player)
            self._guesses[player.id] = []
            self._status = SETUP
            return self._snapshot()

    def set_secret(self, player_id, raw):
        with self._lock:
            self._check_player(player_id)
            if player_id in self._secrets:
                raise DuelConflict("You have already set your secret code.")
            if self._status != SETUP:
                raise DuelConflict("You can't set a secret code yet.")
            self._secrets[player_id] = rules.parse_guess(raw, "A secret code")
            if len(self._secrets) == 2:
                self._status = IN_PROGRESS
                self._turn = self._players[1].id  # the joiner guesses first
            return self._snapshot()

    def make_guess(self, player_id, raw):
        """Play one turn and return the new state.

        A refused or invalid guess does not use up the turn.
        """
        with self._lock:
            self._check_player(player_id)
            if self._status == FINISHED:
                raise DuelConflict("This duel is over.")
            if self._status != IN_PROGRESS:
                raise DuelConflict("The duel hasn't started yet.")
            if player_id != self._turn:
                raise DuelConflict("It isn't your turn yet.")
            guess = rules.parse_guess(raw)
            host, joiner = (player.id for player in self._players)
            opponent = joiner if player_id == host else host
            exact, partial = rules.score(self._secrets[opponent], guess)
            self._guesses[player_id].append(Turn(guess, exact, partial))
            if player_id == joiner:
                self._turn = host  # the host always gets to finish the round
            else:
                self._end_round(host, joiner)
            return self._snapshot()

    def state(self):
        with self._lock:
            return self._snapshot()

    def _check_player(self, player_id):
        if all(player.id != player_id for player in self._players):
            raise NotAPlayer()

    def _end_round(self, host, joiner):
        cracked = [
            player_id for player_id in (host, joiner)
            if any(turn.exact == rules.CODE_LENGTH for turn in self._guesses[player_id])
        ]
        if len(cracked) == 1:
            self._winner = cracked[0]
        elif cracked or len(self._guesses[host]) >= rules.MAX_GUESSES:
            self._draw = True
        else:
            self._turn = joiner
            return
        self._status = FINISHED
        self._turn = None

    def _snapshot(self):
        return DuelState(
            id=self.id,
            status=self._status,
            players=tuple(
                PlayerState(p.id, p.name, self._secrets.get(p.id),
                            tuple(self._guesses[p.id]))
                for p in self._players
            ),
            turn=self._turn,
            winner=self._winner,
            draw=self._draw,
            max_guesses=rules.MAX_GUESSES,
        )
