"""Routing, request validation and JSON shapes. Knows nothing about sockets."""

from .duel import Conflict, NotAPlayer
from .duel_api import DuelApi
from .duel_store import DuelStore, UnknownDuel
from .game import GameFinished
from .http_json import BadRequest, error, feedback_view, read_field
from .players import InvalidName, PlayerStore
from .rules import InvalidGuess
from .store import UnknownGame


def game_view(game, fields):
    """Finish a response about a game. The only place the secret is revealed."""
    if game.finished:
        fields["secret"] = list(game.secret)
    return fields


def state_view(game):
    return game_view(game, {
        "id": game.id,
        "status": game.status,
        "maxGuesses": game.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": [
            {"guess": list(r.guess), "feedback": feedback_view(r)}
            for r in game.records
        ],
    })


class Api:
    def __init__(self, store, players=None, duels=None):
        self._store = store
        self._duel_api = DuelApi(players or PlayerStore(), duels or DuelStore())

    def handle(self, method, path, body, authorization=None):
        """Return (status, response dict) for one request."""
        try:
            match method, path.partition("?")[0].split("/"):
                case "GET", ["", "health"]:
                    return 200, {"status": "ok"}
                case "POST", ["", "games"]:
                    return self._create()
                case "GET", ["", "games", game_id]:
                    return self._show(game_id)
                case "POST", ["", "games", game_id, "guesses"]:
                    return self._guess(game_id, body)
                case "POST", ["", "players"]:
                    return self._duel_api.register(body)
                case "POST", ["", "duels"]:
                    action, duel_id = "create", None
                case "GET", ["", "lobby"]:
                    action, duel_id = "lobby", None
                case "GET", ["", "duels", duel_id]:
                    action = "show"
                case "POST", ["", "duels", duel_id, "join"]:
                    action = "join"
                case "POST", ["", "duels", duel_id, "secret"]:
                    action = "secret"
                case "POST", ["", "duels", duel_id, "guesses"]:
                    action = "guess"
                case _:
                    return error(404, "not found")
            return self._duel_api.handle(action, duel_id, body, authorization)
        except UnknownGame:
            return error(404, "unknown game")
        except UnknownDuel:
            return error(404, "unknown duel")
        except NotAPlayer:
            return error(403, "you are not a player in this duel")
        except (GameFinished, Conflict) as exc:
            return error(409, str(exc))
        except (BadRequest, InvalidGuess, InvalidName) as exc:
            return error(400, str(exc))

    def _create(self):
        game = self._store.create()
        with self._store.locked(game.id) as game:
            return 201, state_view(game)

    def _show(self, game_id):
        with self._store.locked(game_id) as game:
            return 200, state_view(game)

    def _guess(self, game_id, body):
        with self._store.locked(game_id) as game:
            # A finished game is reported before anything wrong with the body.
            if game.finished:
                raise GameFinished("the game is already finished")
            record = game.submit(read_field(body, "guess", "list"))
            return 200, game_view(game, {
                "feedback": feedback_view(record),
                "status": game.status,
                "guessesLeft": game.guesses_left,
            })
