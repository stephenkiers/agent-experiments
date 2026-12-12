"""Practice games and where they are kept (in memory for now)."""

import threading
import uuid

from . import rules

MAX_GUESSES = 8

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class GameNotFound(LookupError):
    pass


class GameFinished(Exception):
    pass


class Game:
    def __init__(self, secret):
        self.id = uuid.uuid4().hex
        self.secret = secret
        self.max_guesses = MAX_GUESSES
        self.status = IN_PROGRESS
        self.history = []  # (guess, exact, partial)

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.history)

    def guess(self, raw):
        """Play one turn. An invalid guess raises and does not use up a turn."""
        if self.status != IN_PROGRESS:
            raise GameFinished
        guess = rules.parse_guess(raw)
        exact, partial = rules.score(self.secret, guess)
        self.history.append((guess, exact, partial))
        if exact == len(self.secret):
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return exact, partial


class GameStore:
    """All games, safe to use from many request threads.

    Methods return plain dicts built while the lock is held, so a reply never
    mixes the states from before and after another player's request.
    """

    def __init__(self, new_secret=rules.new_secret):
        self._new_secret = new_secret
        self._games = {}
        self._lock = threading.Lock()

    def create(self):
        with self._lock:
            game = Game(self._new_secret())
            self._games[game.id] = game
            return _state_view(game)

    def get(self, game_id):
        with self._lock:
            return _state_view(self._find(game_id))

    def guess(self, game_id, raw):
        with self._lock:
            game = self._find(game_id)
            exact, partial = game.guess(raw)
            return _with_secret_if_finished(game, {
                "feedback": {"exact": exact, "partial": partial},
                "status": game.status,
                "guessesLeft": game.guesses_left,
            })

    def _find(self, game_id):
        try:
            return self._games[game_id]
        except KeyError:
            raise GameNotFound(game_id) from None


def _state_view(game):
    return _with_secret_if_finished(game, {
        "id": game.id,
        "status": game.status,
        "maxGuesses": game.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": [
            {"guess": list(guess), "feedback": {"exact": exact, "partial": partial}}
            for guess, exact, partial in game.history
        ],
    })


def _with_secret_if_finished(game, view):
    """The only place the secret is ever put into a reply."""
    if game.status != IN_PROGRESS:
        view["secret"] = list(game.secret)
    return view
