"""A single practice game and the in-memory collection of games."""

import threading
import uuid

from . import rules

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class GameNotFound(LookupError):
    pass


class GameFinished(Exception):
    pass


class Game:
    """Not thread-safe on its own; GameStore serialises access."""

    def __init__(self, game_id, secret, max_guesses=rules.MAX_GUESSES):
        self.id = game_id
        self.secret = list(secret)
        self.max_guesses = max_guesses
        self.status = IN_PROGRESS
        self.history = []

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.history)

    def guess(self, raw):
        if self.status != IN_PROGRESS:
            raise GameFinished("the game is already finished")
        guess = rules.parse_guess(raw)  # raises before a turn is used
        exact, partial = rules.score(self.secret, guess)
        feedback = {"exact": exact, "partial": partial}
        self.history.append({"guess": guess, "feedback": feedback})
        if exact == len(self.secret):
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return feedback

    def _reveal(self, view):
        # The only place the secret leaves the game: never while in progress.
        if self.status != IN_PROGRESS:
            view["secret"] = list(self.secret)
        return view

    def state(self):
        return self._reveal({
            "id": self.id,
            "status": self.status,
            "maxGuesses": self.max_guesses,
            "guessesLeft": self.guesses_left,
            "guesses": list(self.history),
        })

    def guess_result(self, feedback):
        return self._reveal({
            "feedback": feedback,
            "status": self.status,
            "guessesLeft": self.guesses_left,
        })


class GameStore:
    def __init__(self, make_secret=rules.new_secret):
        self._games = {}
        self._lock = threading.Lock()
        self._make_secret = make_secret

    def create(self):
        with self._lock:
            game = Game(uuid.uuid4().hex, self._make_secret())
            self._games[game.id] = game
            return game.state()

    def state(self, game_id):
        with self._lock:
            return self._find(game_id).state()

    def guess(self, game_id, raw):
        with self._lock:
            game = self._find(game_id)
            return game.guess_result(game.guess(raw))

    def _find(self, game_id):
        try:
            return self._games[game_id]
        except KeyError:
            raise GameNotFound("unknown game") from None
