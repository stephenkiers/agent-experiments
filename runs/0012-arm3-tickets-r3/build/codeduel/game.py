"""State of a single game: history, status and turns."""
from . import rules
from .rules import MAX_GUESSES

IN_PROGRESS, WON, LOST = "in_progress", "won", "lost"


class GameFinished(Exception):
    """Raised on a guess for a game that is already won or lost."""


class Game:
    def __init__(self, game_id, secret, max_guesses=MAX_GUESSES):
        self.id = game_id
        self.secret = tuple(secret)
        self.max_guesses = max_guesses
        self.history = []  # (guess, Feedback), oldest first

    @property
    def status(self):
        # No guess is accepted after a win, so only the last one can be it.
        if self.history and self.history[-1][0] == self.secret:
            return WON
        if len(self.history) >= self.max_guesses:
            return LOST
        return IN_PROGRESS

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.history)

    def add_guess(self, guess):
        """Play a guess already validated by rules.parse_guess."""
        if self.status != IN_PROGRESS:
            raise GameFinished()
        feedback = rules.score(self.secret, guess)
        self.history.append((guess, feedback))
        return feedback
