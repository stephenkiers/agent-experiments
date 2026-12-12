"""Holds and saves the games, and describes them as the contract's JSON shapes."""

import copy
import threading
import uuid

from .game import NORMAL, Game, random_code
from .players import Unauthorised


class UnknownGame(Exception):
    pass


class NotYourGame(Exception):
    pass


class GameService:
    def __init__(self, store, make_secret=random_code):
        self._store = store
        self._make_secret = make_secret
        self._games = {i: Game.from_data(d) for i, d in store.load("game").items()}
        # One lock for all games: each operation is tiny.
        self._lock = threading.Lock()

    # A "caller" is the player id behind a valid token, or None without one.

    def create(self, rules=NORMAL, owner=None):
        with self._lock:
            game_id = uuid.uuid4().hex
            game = Game(self._make_secret(rules), rules, owner)
            self._save(game_id, game)
            return self._state(game_id, game)

    def get(self, game_id, caller=None):
        with self._lock:
            return self._state(game_id, self._find(game_id, caller))

    def owned_by(self, player_id):
        """Return the states of the player's games, oldest first."""
        with self._lock:
            return {
                "games": [
                    self._state(game_id, game)
                    for game_id, game in self._games.items()
                    if game.owner == player_id
                ]
            }

    def guess(self, game_id, value, caller=None):
        with self._lock:
            game = copy.deepcopy(self._find(game_id, caller))
            feedback = game.guess(value)
            self._save(game_id, game)
            result = {
                "feedback": feedback,
                "status": game.status,
                "guessesLeft": game.guesses_left,
            }
            return self._reveal(game, result)

    def hint(self, game_id, caller=None):
        with self._lock:
            game = copy.deepcopy(self._find(game_id, caller))
            hint = game.hint()
            self._save(game_id, game)
            return {**hint, "guessesLeft": game.guesses_left, "status": game.status}

    def _save(self, game_id, game):
        self._store.save(("game", game_id, game.to_data()))
        self._games[game_id] = game

    def _find(self, game_id, caller):
        """Return the game, if it exists and the caller may see and play it."""
        try:
            game = self._games[game_id]
        except KeyError:
            raise UnknownGame("We can't find that game.") from None
        if game.owner is not None:
            if caller is None:
                raise Unauthorised("Pick a name before you play.")
            if caller != game.owner:
                raise NotYourGame("That game belongs to someone else.")
        return game

    def _state(self, game_id, game):
        state = {
            "id": game_id,
            "owner": game.owner,
            "status": game.status,
            "difficulty": game.rules.difficulty,
            "maxGuesses": game.max_guesses,
            "guessesLeft": game.guesses_left,
            "guesses": list(game.guesses),
            "hints": list(game.hints),
        }
        return self._reveal(game, state)

    @staticmethod
    def _reveal(game, body):
        """The secret is only ever added once the game is finished."""
        if game.finished:
            body["secret"] = list(game.secret)
        return body
