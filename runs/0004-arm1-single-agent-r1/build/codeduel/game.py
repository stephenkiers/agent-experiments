"""Rules of the game. Knows nothing about HTTP or storage."""

import secrets
from collections import Counter

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class InvalidGuess(ValueError):
    pass


class GameOver(Exception):
    pass


def random_code():
    return [secrets.choice(COLOURS) for _ in range(CODE_LENGTH)]


def parse_code(value):
    """Return the guess as lower-case colours, or raise InvalidGuess."""
    if not isinstance(value, list) or len(value) != CODE_LENGTH:
        raise InvalidGuess(f"Pick exactly {CODE_LENGTH} colours.")
    code = [peg.lower() if isinstance(peg, str) else None for peg in value]
    if any(peg not in COLOURS for peg in code):
        raise InvalidGuess("Only use these colours: " + ", ".join(COLOURS) + ".")
    return code


def score(secret, guess):
    """Return (exact, partial). Each peg is counted at most once."""
    exact = sum(s == g for s, g in zip(secret, guess))
    same_colour = sum((Counter(secret) & Counter(guess)).values())
    return exact, same_colour - exact


class Game:
    def __init__(self, secret=None, max_guesses=MAX_GUESSES):
        self.secret = random_code() if secret is None else list(secret)
        self.max_guesses = max_guesses
        self.guesses = []  # (code, (exact, partial))
        self.status = IN_PROGRESS

    @property
    def finished(self):
        return self.status != IN_PROGRESS

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.guesses)

    def guess(self, value):
        """Play one turn. A rejected guess does not use up the turn."""
        if self.finished:
            raise GameOver("This game is over. Start a new one to play again.")
        code = parse_code(value)
        feedback = score(self.secret, code)
        self.guesses.append((code, feedback))
        if feedback[0] == len(self.secret):
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return feedback
