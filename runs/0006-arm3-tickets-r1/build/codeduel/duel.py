"""Rules of one duel. No names, tokens, storage, JSON, HTTP or threads here."""

from __future__ import annotations

from .game import CODE_LENGTH, MAX_GUESSES, Feedback, Turn, parse_guess, score

WAITING, SETUP, IN_PROGRESS, FINISHED = "waiting", "setup", "in_progress", "finished"


class NotInDuel(Exception):
    """str(e) is shown to the player."""


class NotAllowed(Exception):
    """str(e) is shown to the player."""


class Duel:
    def __init__(self, host_id, max_guesses=MAX_GUESSES):
        self.max_guesses = max_guesses
        self._host = host_id
        self._joiner = None
        self._secrets = {}  # player id -> tuple of colours
        self._turns = {host_id: []}  # player id -> list of Turn, oldest first

    @property
    def player_ids(self) -> tuple:
        if self._joiner is None:
            return (self._host,)
        return (self._host, self._joiner)

    @property
    def status(self) -> str:
        if self._joiner is None:
            return WAITING
        if len(self._secrets) < 2:
            return SETUP
        return FINISHED if self._is_over() else IN_PROGRESS

    @property
    def turn(self) -> str | None:
        if self.status != IN_PROGRESS:
            return None
        # The joiner goes first, so equal counts mean a new round.
        return self._joiner if self._round_complete() else self._host

    @property
    def winner(self) -> str | None:
        if self.status != FINISHED:
            return None
        crackers = [p for p in self.player_ids if self._cracked(p)]
        return crackers[0] if len(crackers) == 1 else None

    @property
    def draw(self) -> bool:
        return self.status == FINISHED and self.winner is None

    def check_player(self, player_id) -> None:
        if player_id not in self.player_ids:
            raise NotInDuel("You're not playing in this duel.")

    def join(self, player_id) -> None:
        if player_id == self._host:
            raise NotAllowed("You can't join your own duel.")
        if self.status != WAITING:
            raise NotAllowed("This duel already has two players.")
        self._joiner = player_id
        self._turns[player_id] = []

    def set_secret(self, player_id, value) -> None:
        self.check_player(player_id)
        if self.status == WAITING:
            raise NotAllowed("Wait for another player to join first.")
        if player_id in self._secrets:
            raise NotAllowed("Your secret code is already set.")
        # Both secrets are set in any later status, so this is SETUP.
        self._secrets[player_id] = parse_guess(value)

    def guess(self, player_id, value) -> Feedback:
        self.check_player(player_id)
        status = self.status
        if status == FINISHED:
            raise NotAllowed("This duel is finished.")
        if status != IN_PROGRESS:
            raise NotAllowed("Both players need to set a secret code first.")
        if player_id != self.turn:
            raise NotAllowed("It's not your turn yet.")
        guess = parse_guess(value)
        feedback = score(self._secrets[self._opponent(player_id)], guess)
        self._turns[player_id].append(Turn(guess, feedback))
        return feedback

    def has_secret(self, player_id) -> bool:
        self.check_player(player_id)
        return player_id in self._secrets

    def secret(self, player_id) -> tuple | None:
        self.check_player(player_id)
        return self._secrets.get(player_id)

    def turns(self, player_id) -> tuple:
        self.check_player(player_id)
        return tuple(self._turns[player_id])

    def guesses_left(self, player_id) -> int:
        return self.max_guesses - len(self.turns(player_id))

    # The methods below expect two players.

    def _opponent(self, player_id):
        return self._joiner if player_id == self._host else self._host

    def _round_complete(self) -> bool:
        return len(self._turns[self._host]) == len(self._turns[self._joiner])

    def _cracked(self, player_id) -> bool:
        # The duel ends with the round, so any crack is from the last round.
        return any(t.feedback.exact == CODE_LENGTH for t in self._turns[player_id])

    def _is_over(self) -> bool:
        if not self._round_complete():
            return False
        return (
            self._cracked(self._host)
            or self._cracked(self._joiner)
            or self.guesses_left(self._host) <= 0
        )
