"""Rules for a duel between two players. Knows nothing about HTTP or storage.

The player who joined guesses first, and the two take turns. A round is one
guess each, and the duel is only decided at the end of a round, so both players
always get the same number of guesses. A player may also give up, which hands
the duel to the other player at once. A finished duel can have one rematch: a new
duel between the same two players with the roles swapped.

A private duel has a code, which its host gives to a friend so they can join.
"""

from .game import DIFFICULTIES, IN_PROGRESS, NORMAL, WON, Game, parse_code

WAITING = "waiting"
SETUP = "setup"
FINISHED = "finished"


class Conflict(Exception):
    """The move is not allowed at this point in the duel."""


class Duel:
    def __init__(self, host, rules=NORMAL, code=None):
        self.host = host
        self.code = code  # None unless the duel is private
        self.joiner = None
        self.status = WAITING
        self.rules = rules
        self.max_guesses = rules.max_guesses
        self.turn = None  # player id
        self.winner = None  # player id
        self.forfeited_by = None  # player id
        self.rematch_id = None  # duel id
        self.secrets = {}  # player id -> that player's own secret
        self._boards = {}  # player id -> Game against the opponent's secret

    def to_data(self):
        """Everything about the duel, as plain values that can be saved."""
        return {
            "difficulty": self.rules.difficulty,
            "host": self.host,
            "code": self.code,
            "joiner": self.joiner,
            "status": self.status,
            "maxGuesses": self.max_guesses,
            "turn": self.turn,
            "winner": self.winner,
            "forfeitedBy": self.forfeited_by,
            "rematchId": self.rematch_id,
            "secrets": self.secrets,
            "boards": {p: board.to_data() for p, board in self._boards.items()},
        }

    @classmethod
    def from_data(cls, data):
        # Data saved before there were difficulties is all normal.
        rules = DIFFICULTIES[data.get("difficulty", NORMAL.difficulty)]
        # Data saved before there were private duels has no codes.
        duel = cls(data["host"], rules, data.get("code"))
        duel.joiner = data["joiner"]
        duel.status = data["status"]
        duel.max_guesses = data["maxGuesses"]
        duel.turn = data["turn"]
        duel.winner = data["winner"]
        # Data saved before players could give up has no forfeits.
        duel.forfeited_by = data.get("forfeitedBy")
        # Nor does data saved before there were rematches have any of those.
        duel.rematch_id = data.get("rematchId")
        duel.secrets = dict(data["secrets"])
        duel._boards = {p: Game.from_data(b) for p, b in data["boards"].items()}
        return duel

    @property
    def players(self):
        """Player ids, host first."""
        return [p for p in (self.host, self.joiner) if p is not None]

    @property
    def private(self):
        return self.code is not None

    @property
    def draw(self):
        return self.status == FINISHED and self.winner is None

    def join(self, player):
        if self.status != WAITING:
            raise Conflict("Someone else is already playing this duel.")
        if player == self.host:
            raise Conflict("You can't join your own duel.")
        self.joiner = player
        self.status = SETUP

    def set_secret(self, player, value):
        if self.status != SETUP:
            raise Conflict("You can't set a secret code now.")
        if player in self.secrets:
            raise Conflict("Your secret code is already locked in.")
        self.secrets[player] = parse_code(value, self.rules)
        if len(self.secrets) == 2:
            self._boards = {
                self.host: Game(self.secrets[self.joiner], self.rules),
                self.joiner: Game(self.secrets[self.host], self.rules),
            }
            self.status = IN_PROGRESS
            self.turn = self.joiner

    def guess(self, player, value):
        if self.status != IN_PROGRESS:
            raise Conflict("You can't guess now.")
        if player != self.turn:
            raise Conflict("Wait for your turn.")
        feedback = self._boards[player].guess(value)
        if player == self.joiner:
            self.turn = self.host
        else:
            self._end_round()
        return feedback

    def forfeit(self, player):
        """Give up. The caller must be one of the duel's players."""
        if self.status not in (SETUP, IN_PROGRESS):
            raise Conflict("You can't give up this duel now.")
        self.forfeited_by = player
        self.winner = next(p for p in self.players if p != player)
        self.status = FINISHED
        self.turn = None

    def rematch(self, rematch_id, code=None):
        """Return the new duel, ready for secrets, and remember its id."""
        if self.status != FINISHED:
            raise Conflict("You can only have a rematch once the duel is over.")
        if self.rematch_id is not None:
            raise Conflict("This duel already has a rematch.")
        duel = Duel(self.joiner, self.rules, code)
        duel.join(self.host)
        self.rematch_id = rematch_id
        return duel

    def guesses(self, player):
        board = self._boards.get(player)
        return list(board.guesses) if board else []

    def guesses_left(self, player):
        return self._boards[player].guesses_left

    def _end_round(self):
        cracked = [p for p in self.players if self._boards[p].status == WON]
        if cracked or self.guesses_left(self.host) == 0:
            self.status = FINISHED
            self.turn = None
            self.winner = cracked[0] if len(cracked) == 1 else None
        else:
            self.turn = self.joiner
