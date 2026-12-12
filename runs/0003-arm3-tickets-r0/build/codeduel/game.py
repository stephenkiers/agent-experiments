"""One game: turns, status and the guess limit."""

from collections import namedtuple

from .rules import MAX_GUESSES, parse_guess, score


class GameFinished(Exception):
    """A guess was made on a game that is already won or lost."""


Turn = namedtuple("Turn", "guess feedback")


class Game:
    def __init__(self, game_id: str, secret: tuple, max_guesses: int = MAX_GUESSES):
        self.id = game_id
        self.secret = secret
        self.max_guesses = max_guesses
        self.turns = []  # oldest first

    @property
    def status(self) -> str:
        if self.turns and self.turns[-1].feedback.exact == len(self.secret):
            return "won"
        if self.guesses_left == 0:
            return "lost"
        return "in_progress"

    @property
    def guesses_left(self) -> int:
        return self.max_guesses - len(self.turns)

    @property
    def finished(self) -> bool:
        return self.status != "in_progress"

    def submit(self, raw_guess: object) -> Turn:
        """Play one guess. An invalid guess changes nothing."""
        if self.finished:
            raise GameFinished("This game is over. Start a new one!")
        guess = parse_guess(raw_guess)
        turn = Turn(guess, score(self.secret, guess))
        self.turns.append(turn)
        return turn
