"""One duel's state and how it changes.

Only the facts are stored: the two players, their secrets and their guesses.
Status, turn and result are worked out from them.
"""

from . import rules

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"


class NotInDuel(Exception):
    """The player is not one of the duel's two players."""


class Conflict(Exception):
    """The duel does not allow this now. The message is safe to show to a child."""


class Duel:
    def __init__(self, duel_id, host, max_guesses):
        self.id = duel_id
        self.host = host
        self.guest = None
        self.max_guesses = max_guesses
        self.secrets = {}  # player id -> code
        self.history = {host.id: []}  # player id -> [(guess, (exact, partial))]

    @property
    def players(self):
        """The host first, then the guest if there is one."""
        return (self.host,) if self.guest is None else (self.host, self.guest)

    @property
    def status(self):
        if self.guest is None:
            return WAITING
        if len(self.secrets) < 2:
            return SETUP
        return FINISHED if self._over() else IN_PROGRESS

    @property
    def turn(self):
        """The id of the player to guess next, or None. The guest goes first."""
        if self.status != IN_PROGRESS:
            return None
        if len(self.history[self.guest.id]) == len(self.history[self.host.id]):
            return self.guest.id
        return self.host.id

    @property
    def winner(self):
        """The id of the only player who cracked the code, once finished."""
        if self.status != FINISHED:
            return None
        cracked = [player.id for player in self.players if self._cracked(player.id)]
        return cracked[0] if len(cracked) == 1 else None

    @property
    def draw(self):
        return self.status == FINISHED and self.winner is None

    def guesses_left(self, player_id):
        return self.max_guesses - len(self.history[player_id])

    def _cracked(self, player_id):
        return any(exact == rules.CODE_LENGTH
                   for _, (exact, _) in self.history[player_id])

    def _over(self):
        ids = [player.id for player in self.players]
        # Only at the end of a round, so that both have had the same turns.
        if len({len(self.history[i]) for i in ids}) != 1:
            return False
        return any(map(self._cracked, ids)) or self.guesses_left(ids[0]) <= 0

    def require_player(self, player_id):
        if all(player.id != player_id for player in self.players):
            raise NotInDuel()

    def join(self, player):
        if player.id == self.host.id:
            raise Conflict("You can't join your own duel.")
        if self.status != WAITING:
            raise Conflict("Someone has already joined this duel.")
        self.guest = player
        self.history[player.id] = []

    def check_can_set_secret(self, player_id):
        self.require_player(player_id)
        if self.status == WAITING:
            raise Conflict("Wait for someone to join first.")
        if player_id in self.secrets:
            raise Conflict("Your secret code is already set.")

    def set_secret(self, player_id, raw):
        self.check_can_set_secret(player_id)
        self.secrets[player_id] = rules.parse_code(raw, "secret code")

    def check_can_guess(self, player_id):
        self.require_player(player_id)
        status = self.status
        if status == FINISHED:
            raise Conflict("This duel is already over.")
        if status != IN_PROGRESS:
            raise Conflict("The duel hasn't started yet.")
        if self.turn != player_id:
            raise Conflict("It's not your turn yet.")

    def make_guess(self, player_id, raw):
        """Guess the other player's code and return (exact, partial)."""
        self.check_can_guess(player_id)
        guess = rules.parse_guess(raw)
        opponent = next(p for p in self.players if p.id != player_id)
        feedback = rules.score(self.secrets[opponent.id], guess)
        self.history[player_id].append((guess, feedback))
        return feedback
