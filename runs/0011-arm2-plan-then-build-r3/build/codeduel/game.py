"""One game's state and how it changes."""

from . import rules

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class GameFinished(Exception):
    """A guess was made on a game that is already over."""


class Game:
    def __init__(self, game_id, secret, max_guesses):
        self.id = game_id
        self.secret = tuple(secret)
        self.max_guesses = max_guesses
        self.history = []  # (guess, (exact, partial)) pairs

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.history)

    @property
    def status(self):
        if self.history and self.history[-1][1][0] == len(self.secret):
            return WON
        if self.guesses_left <= 0:
            return LOST
        return IN_PROGRESS

    @property
    def finished(self):
        return self.status != IN_PROGRESS

    def make_guess(self, raw):
        """Play a guess and return its (exact, partial) feedback."""
        if self.finished:
            raise GameFinished()
        guess = rules.parse_guess(raw)
        feedback = rules.score(self.secret, guess)
        self.history.append((guess, feedback))
        return feedback
