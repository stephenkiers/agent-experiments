"""A single practice game and the saved collection of games."""

import copy
import threading
import uuid

from . import rules

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"

MAX_HINTS = 2  # per game


class GameNotFound(Exception):
    pass


class SignInNeeded(Exception):
    """The game has an owner, and the caller is not signed in."""


class NotYourGame(Exception):
    pass


class GameFinished(Exception):
    pass


class HintRefused(Exception):
    """The message is shown to the player."""


class Game:
    def __init__(self, game_id, difficulty, secret, owner=None):
        self.id = game_id
        self.owner = owner  # a player id; None for an anonymous game
        self.difficulty = difficulty
        self.secret = secret
        self.status = IN_PROGRESS
        self.history = []  # (guess, exact, partial)
        self.hints = []  # positions of the secret shown, in the order given

    def to_record(self):
        return {"difficulty": self.difficulty.name,
                "secret": self.secret, "status": self.status,
                "history": self.history, "hints": self.hints,
                "owner": self.owner}

    @classmethod
    def from_record(cls, game_id, record):
        # Games saved before there were difficulties are normal ones.
        difficulty = rules.DIFFICULTIES[record.get("difficulty", "normal")]
        # Games saved before there were owners are anonymous.
        game = cls(game_id, difficulty, tuple(record["secret"]),
                   record.get("owner"))
        game.status = record["status"]
        game.history = [(tuple(guess), exact, partial)
                        for guess, exact, partial in record["history"]]
        # Games saved before there were hints have none.
        game.hints = list(record.get("hints", []))
        return game

    def check_access(self, player):
        """Refuse a player (None if not signed in) who may not see this game."""
        if self.owner is None:
            return
        if player is None:
            raise SignInNeeded
        if player.id != self.owner:
            raise NotYourGame

    @property
    def finished(self):
        return self.status != IN_PROGRESS

    @property
    def guesses_left(self):
        return self.difficulty.max_guesses - len(self.history) - len(self.hints)

    def guess(self, value):
        """Play one turn. A rejected guess does not use up a turn."""
        if self.finished:
            raise GameFinished
        guess = rules.parse_guess(value, self.difficulty)
        exact, partial = rules.score(self.secret, guess)
        self.history.append((guess, exact, partial))
        if exact == self.difficulty.code_length:
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return exact, partial

    def hint(self):
        """Show one more peg of the secret, at the price of a guess.

        Return its position. A refused hint costs nothing.
        """
        if self.finished:
            raise GameFinished
        if len(self.hints) >= MAX_HINTS:
            raise HintRefused(f"You've used all {MAX_HINTS} hints.")
        if self.guesses_left <= 1:
            raise HintRefused("Save your last turn for a guess!")
        position = next(p for p in range(self.difficulty.code_length)
                        if p not in self.hints)
        self.hints.append(position)
        return position


# The views below are the only way game data leaves this module, so that the
# secret cannot be revealed before the game is finished.

def _feedback(exact, partial):
    return {"exact": exact, "partial": partial}


def _hint(game, position):
    return {"position": position, "colour": game.secret[position]}


def _with_secret(game, view):
    if game.finished:
        view["secret"] = list(game.secret)
    return view


def _state_view(game):
    return _with_secret(game, {
        "id": game.id,
        "owner": game.owner,
        "status": game.status,
        "difficulty": game.difficulty.name,
        "maxGuesses": game.difficulty.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": [
            {"guess": list(guess), "feedback": _feedback(exact, partial)}
            for guess, exact, partial in game.history
        ],
        "hints": [_hint(game, position) for position in game.hints],
    })


class GameStore:
    """Thread-safe: one lock covers every read and change of any game."""

    def __init__(self, database, new_secret=rules.new_secret):
        self._database = database
        self._games = {
            game_id: Game.from_record(game_id, record)
            for game_id, record in database.load("game")}
        self._lock = threading.Lock()
        self._new_secret = new_secret

    def create(self, difficulty, player=None):
        """Start a game, owned by `player` unless that is None."""
        game = Game(uuid.uuid4().hex, difficulty, self._new_secret(difficulty),
                    None if player is None else player.id)
        with self._lock:
            self._save(game)
            return _state_view(game)

    def of_player(self, player):
        """The state of every game this player owns, oldest first."""
        with self._lock:
            return [_state_view(game) for game in self._games.values()
                    if game.owner == player.id]

    def state(self, game_id, player=None):
        with self._lock:
            return _state_view(self._find(game_id, player))

    def guess(self, game_id, value, player=None):
        with self._lock:
            game = copy.deepcopy(self._find(game_id, player))  # kept only if saved
            exact, partial = game.guess(value)
            self._save(game)
            return _with_secret(game, {
                "feedback": _feedback(exact, partial),
                "status": game.status,
                "guessesLeft": game.guesses_left,
            })

    def hint(self, game_id, player=None):
        with self._lock:
            game = copy.deepcopy(self._find(game_id, player))  # kept only if saved
            position = game.hint()
            self._save(game)
            return {**_hint(game, position),
                    "guessesLeft": game.guesses_left,
                    "status": game.status}

    def _save(self, game):
        self._database.save(("game", game.id, game.to_record()))
        self._games[game.id] = game

    def _find(self, game_id, player):
        """The game, if this player may use it. The caller must hold the lock."""
        try:
            game = self._games[game_id]
        except KeyError:
            raise GameNotFound from None
        game.check_access(player)
        return game
