"""Practice games and the store that holds and saves them."""

import copy
import secrets
import threading
import uuid

from . import rules
from .changes import Change

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class UnknownGame(LookupError):
    pass


class SignInNeeded(Exception):
    """The game has an owner and the caller has not said who they are."""


class NotYourGame(Exception):
    pass


class GameFinished(Exception):
    pass


class NoHint(Exception):
    """A hint may not be given now. The message is shown to the player."""


class Game:
    def __init__(self, secret, mode=rules.NORMAL, owner=None):
        self.id = uuid.uuid4().hex
        self.owner = owner  # a player id; None means anyone may play
        self.secret = list(secret)
        self.difficulty = mode.name  # games saved without one are normal
        self.max_guesses = mode.max_guesses
        self.status = IN_PROGRESS
        self.guesses = []  # (guess, feedback) pairs, oldest first
        self.hints = []  # {"position", "colour"}, in the order given

    def check_access(self, player):
        """Refuse a caller (a Player, or None) who may not read or play this."""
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
        # Each hint uses up a guess without adding one to the history.
        return self.max_guesses - len(self.guesses) - len(self.hints)

    def guess(self, value):
        """Play one guess and return its feedback. A rejected guess costs nothing."""
        if self.finished:
            raise GameFinished
        colours = rules.parse_guess(value, rules.MODES[self.difficulty])
        feedback = rules.feedback(self.secret, colours)
        self.guesses.append((colours, feedback))
        if feedback["exact"] == len(self.secret):
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return feedback

    def hint(self):
        """Reveal one peg not hinted before. A refused hint costs nothing."""
        if self.finished:
            raise GameFinished
        if len(self.hints) >= rules.MAX_HINTS:
            raise NoHint("You've had all your hints for this game.")
        if self.guesses_left <= 1:
            raise NoHint("You only have one guess left, so save it for guessing!")
        hinted = {hint["position"] for hint in self.hints}
        position = secrets.choice(
            [i for i in range(len(self.secret)) if i not in hinted]
        )
        hint = {"position": position, "colour": self.secret[position]}
        self.hints.append(hint)
        return hint


def _record(game):
    """The saved form of a game."""
    return "game", game.id, vars(game)


def _restore(data):
    game = Game(data["secret"])
    vars(game).update(data)
    return game


class GameStore:
    """Thread-safe: every read or change of a game happens under one lock."""

    def __init__(self, database, make_secret=rules.new_secret):
        self._database = database
        self._make_secret = make_secret
        self._games = {
            key: _restore(data) for key, data in database.read("game").items()
        }
        self._lock = threading.Lock()

    def create(self, mode, player=None):
        owner = None if player is None else player.id
        game = Game(self._make_secret(mode), mode, owner)
        with self._lock:
            self._save(game)
            return _state(game)

    def state(self, game_id, player=None):
        with self._lock:
            return _state(self._find(game_id, player))

    def of_player(self, player):
        """Every game the player owns, oldest first."""
        with self._lock:
            return [
                _state(game)
                for game in self._games.values()
                if game.owner == player.id
            ]

    def removal_of(self, player):
        """The Change that removes every game the player owns."""
        with self._lock:
            ids = [key for key, game in self._games.items() if game.owner == player.id]

        def apply():
            with self._lock:
                for key in ids:
                    del self._games[key]

        return Change([], [("game", key) for key in ids], apply)

    def guess(self, game_id, value, player=None):
        with self._lock:
            game = copy.deepcopy(self._find(game_id, player))
            feedback = game.guess(value)
            self._save(game)
            result = {
                "feedback": dict(feedback),
                "status": game.status,
                "guessesLeft": game.guesses_left,
            }
            return _reveal_if_finished(game, result)

    def hint(self, game_id, player=None):
        with self._lock:
            game = copy.deepcopy(self._find(game_id, player))
            hint = game.hint()
            self._save(game)
            return {**hint, "guessesLeft": game.guesses_left, "status": game.status}

    def _save(self, game):
        """Keep a new or changed game, on disk first."""
        self._database.write(_record(game))
        self._games[game.id] = game

    def _find(self, game_id, player):
        """The game, if it exists and the caller may use it."""
        try:
            game = self._games[game_id]
        except KeyError:
            raise UnknownGame from None
        game.check_access(player)
        return game


def _state(game):
    """A copy of what the player may see."""
    result = {
        "id": game.id,
        "owner": game.owner,
        "status": game.status,
        "difficulty": game.difficulty,
        "maxGuesses": game.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": rules.history(game.guesses),
        "hints": [dict(hint) for hint in game.hints],
    }
    return _reveal_if_finished(game, result)


def _reveal_if_finished(game, result):
    if game.finished:
        result["secret"] = list(game.secret)
    return result
