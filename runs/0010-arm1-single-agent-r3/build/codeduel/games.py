"""Games in progress, kept in memory."""

import threading
import uuid

from . import rules

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class UnknownGame(LookupError):
    pass


class GameOver(Exception):
    pass


class Game:
    def __init__(self, secret):
        self.id = uuid.uuid4().hex
        self.secret = list(secret)
        self.max_guesses = rules.MAX_GUESSES
        self.guesses = []
        self.status = IN_PROGRESS

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.guesses)

    def guess(self, raw):
        """Play one turn. A rejected guess does not use up a turn."""
        if self.status != IN_PROGRESS:
            raise GameOver
        guess = rules.parse_code(raw)
        feedback = rules.score(self.secret, guess)
        self.guesses.append({"guess": guess, "feedback": feedback})
        if feedback["exact"] == len(self.secret):
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return feedback

    def _with_secret_if_over(self, view):
        # The only place the secret leaves a game.
        if self.status != IN_PROGRESS:
            view["secret"] = list(self.secret)
        return view

    def state(self):
        return self._with_secret_if_over({
            "id": self.id,
            "status": self.status,
            "maxGuesses": self.max_guesses,
            "guessesLeft": self.guesses_left,
            "guesses": list(self.guesses),
        })

    def turn_result(self, feedback):
        return self._with_secret_if_over({
            "feedback": feedback,
            "status": self.status,
            "guessesLeft": self.guesses_left,
        })


class GameStore:
    """Safe to use from many threads at once."""

    def __init__(self, new_secret=rules.new_secret):
        self._new_secret = new_secret
        self._games = {}
        self._lock = threading.Lock()

    def create(self):
        game = Game(self._new_secret())
        with self._lock:
            self._games[game.id] = game
            return game.state()

    def state(self, game_id):
        with self._lock:
            return self._find(game_id).state()

    def guess(self, game_id, raw):
        with self._lock:
            game = self._find(game_id)
            return game.turn_result(game.guess(raw))

    def _find(self, game_id):
        try:
            return self._games[game_id]
        except KeyError:
            raise UnknownGame(game_id) from None
