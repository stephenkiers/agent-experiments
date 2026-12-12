"""Game rules for Code Duel. No HTTP here, so the rules can change without touching the server."""

import random
import threading
import uuid
from dataclasses import dataclass, field

from .errors import ApiError

COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"


class GameError(ApiError):
    """Base class for practice-mode errors that the HTTP layer turns into an error response."""

    status = 400


class InvalidGuess(GameError):
    status = 400


class GameNotFound(GameError):
    status = 404


class GameFinished(GameError):
    status = 409


def score(secret, guess):
    """Return (exact, partial) feedback for a guess against a secret.

    exact: guess pegs with the right colour in the right place.
    partial: guess pegs with the right colour in the wrong place.
    Repeated colours are counted correctly, so each secret peg is matched at most once.
    """
    exact = sum(1 for s, g in zip(secret, guess) if s == g)
    secret_counts = {}
    guess_counts = {}
    for s, g in zip(secret, guess):
        if s != g:
            secret_counts[s] = secret_counts.get(s, 0) + 1
            guess_counts[g] = guess_counts.get(g, 0) + 1
    partial = sum(min(n, secret_counts.get(c, 0)) for c, n in guess_counts.items())
    return exact, partial


def validate_guess(guess):
    """Return the guess as a list of colours, or raise InvalidGuess."""
    if not isinstance(guess, list) or len(guess) != CODE_LENGTH:
        raise InvalidGuess(f"guess must be a list of {CODE_LENGTH} colours")
    for peg in guess:
        if peg not in COLOURS:
            raise InvalidGuess(f"unknown colour: {peg!r}; use one of {', '.join(COLOURS)}")
    return list(guess)


def random_secret(rng=random):
    return [rng.choice(COLOURS) for _ in range(CODE_LENGTH)]


@dataclass
class Game:
    id: str
    secret: list
    max_guesses: int = MAX_GUESSES
    guesses: list = field(default_factory=list)  # entries: {"guess": [...], "feedback": {...}}
    status: str = IN_PROGRESS

    @property
    def guesses_left(self):
        return self.max_guesses - len(self.guesses)

    def make_guess(self, guess):
        if self.status != IN_PROGRESS:
            raise GameFinished("this game is already finished")
        guess = validate_guess(guess)
        exact, partial = score(self.secret, guess)
        self.guesses.append({"guess": guess, "feedback": {"exact": exact, "partial": partial}})
        if exact == CODE_LENGTH:
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return self.guesses[-1]["feedback"]

    def is_finished(self):
        return self.status != IN_PROGRESS

    def to_dict(self):
        body = {
            "id": self.id,
            "status": self.status,
            "maxGuesses": self.max_guesses,
            "guessesLeft": self.guesses_left,
            "guesses": [dict(g) for g in self.guesses],
        }
        if self.is_finished():
            body["secret"] = list(self.secret)
        return body


class GameStore:
    """Holds games in memory. Access is guarded by a lock so threaded requests are safe."""

    def __init__(self, rng=random):
        self._games = {}
        self._lock = threading.Lock()
        self._rng = rng

    def create(self):
        game = Game(id=uuid.uuid4().hex, secret=random_secret(self._rng))
        with self._lock:
            self._games[game.id] = game
        return game

    def _get(self, game_id):
        with self._lock:
            game = self._games.get(game_id)
        if game is None:
            raise GameNotFound("no such game")
        return game

    def get(self, game_id):
        return self._get(game_id)

    def guess(self, game_id, guess):
        game = self._get(game_id)
        with self._lock:
            feedback = game.make_guess(guess)
        return game, feedback
