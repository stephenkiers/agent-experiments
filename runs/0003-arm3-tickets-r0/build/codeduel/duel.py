"""One duel between two players: joining, secrets, turns and the result. Pure."""

from .game import Game, Turn
from .players import Player
from .rules import MAX_GUESSES, parse_guess


class DuelConflict(Exception):
    """An action the duel does not allow now. The message is shown to the child."""


class Duel:
    def __init__(self, duel_id: str, host: Player, max_guesses: int = MAX_GUESSES):
        self.id = duel_id
        self.host = host
        self.max_guesses = max_guesses
        self._joiner = None
        self._secrets = {}  # player id -> that player's own secret
        self._games = {}  # player id -> their guesses at the other's secret

    @property
    def players(self) -> list:
        """The host first, then the joiner if there is one."""
        return [self.host] if self._joiner is None else [self.host, self._joiner]

    @property
    def status(self) -> str:
        if self._joiner is None:
            return "waiting"
        if not self._games:
            return "setup"
        # A round is complete when both have made the same number of guesses,
        # so the host always gets a reply to the joiner's guess.
        host, joiner = (self._games[player.id] for player in self.players)
        round_complete = len(host.turns) == len(joiner.turns)
        # A game is finished when its code is cracked or its guesses are used up.
        cracked = "won" in (host.status, joiner.status)
        used_up = host.finished and joiner.finished
        return "finished" if round_complete and (cracked or used_up) else "in_progress"

    @property
    def turn(self):
        """The id of the player to guess next, or None."""
        if self.status != "in_progress":
            return None
        # The joiner goes first in every round.
        if len(self.turns_of(self._joiner.id)) == len(self.turns_of(self.host.id)):
            return self._joiner.id
        return self.host.id

    @property
    def winner(self):
        """The id of the only player who cracked the code, once finished."""
        if self.status != "finished":
            return None
        cracked = [pid for pid, game in self._games.items() if game.status == "won"]
        return cracked[0] if len(cracked) == 1 else None

    @property
    def draw(self) -> bool:
        return self.status == "finished" and self.winner is None

    def has_player(self, player_id) -> bool:
        return any(player.id == player_id for player in self.players)

    def join(self, player: Player) -> None:
        if player.id == self.host.id:
            raise DuelConflict("You can't join your own duel.")
        if self.status != "waiting":
            raise DuelConflict("Someone else already joined this duel.")
        self._joiner = player

    def set_secret(self, player_id, raw_secret: object) -> None:
        if self.status == "waiting":
            raise DuelConflict("Wait for another player to join.")
        if player_id in self._secrets:
            raise DuelConflict("Your secret code is already locked in.")
        self._secrets[player_id] = parse_guess(raw_secret)
        if len(self._secrets) == len(self.players):
            first, second = (player.id for player in self.players)
            for guesser, opponent in ((first, second), (second, first)):
                self._games[guesser] = Game(
                    self.id, self._secrets[opponent], self.max_guesses
                )

    def guess(self, player_id, raw_guess: object) -> Turn:
        status = self.status
        if status in ("waiting", "setup"):
            raise DuelConflict("The duel hasn't started yet.")
        if status == "finished":
            raise DuelConflict("This duel is over.")
        if player_id != self.turn:
            raise DuelConflict("It's not your turn yet.")
        return self._games[player_id].submit(raw_guess)

    def secret_of(self, player_id):
        """That player's own secret, or None if not set."""
        return self._secrets.get(player_id)

    def turns_of(self, player_id) -> list:
        """That player's guesses, oldest first."""
        game = self._games.get(player_id)
        return list(game.turns) if game else []

    def guesses_left(self, player_id) -> int:
        return self.max_guesses - len(self.turns_of(player_id))
