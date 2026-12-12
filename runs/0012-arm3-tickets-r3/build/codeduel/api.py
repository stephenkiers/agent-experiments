"""Routes, request validation and response shapes. No sockets here."""
import re

from . import rules
from .duel_api import DuelApi
from .game import IN_PROGRESS
from .players import InvalidName, parse_name
from .replies import error, read_object
from .store import DuelStore, PlayerStore

UNKNOWN_GAME = "We can't find that game."
UNKNOWN_PAGE = "We can't find that page."
WRONG_METHOD = "You can't do that here."
NOT_AUTHENTICATED = "We don't know who you are. Pick a name first."
GAME_OVER = "This game is over. Start a new one to keep playing."
UNREADABLE = "We couldn't read your guess. Please try again."


def _add_secret(view, game):
    """The only place a secret enters a response."""
    if game.status != IN_PROGRESS:
        view["secret"] = list(game.secret)
    return view


def _game_view(game):
    return _add_secret({
        "id": game.id,
        "status": game.status,
        "maxGuesses": game.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": [{"guess": list(guess), "feedback": dict(fb._asdict())}
                    for guess, fb in game.history],
    }, game)


def _guess_view(game, feedback):
    return _add_secret({
        "feedback": dict(feedback._asdict()),
        "status": game.status,
        "guessesLeft": game.guesses_left,
    }, game)


class Api:
    def __init__(self, games, players=None, duels=None):
        self._store = games
        self._players = PlayerStore() if players is None else players
        duel_api = DuelApi(DuelStore() if duels is None else duels)
        # (pattern, method, action, needs_player)
        self._routes = (
            (r"/health", "GET", self._health, False),
            (r"/players", "POST", self._create_player, False),
            (r"/games", "POST", self._create, False),
            (r"/games/([^/]+)", "GET", self._show, False),
            (r"/games/([^/]+)/guesses", "POST", self._guess, False),
        ) + tuple(route + (True,) for route in duel_api.routes)

    def handle(self, method, path, body, authorization=None):
        """authorization is the raw Authorization header, or None."""
        path = path.partition("?")[0]
        for pattern, allowed, action, needs_player in self._routes:
            match = re.fullmatch(pattern, path)
            if match:
                if method != allowed:
                    return error(405, WRONG_METHOD)
                if not needs_player:
                    return action(body, *match.groups())
                player = self._authenticate(authorization)
                if player is None:
                    return error(401, NOT_AUTHENTICATED)
                return action(player, body, *match.groups())
        return error(404, UNKNOWN_PAGE)

    def _authenticate(self, authorization):
        """The Player named by a "Bearer <token>" header, or None."""
        parts = (authorization or "").split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return None
        return self._players.find(parts[1])

    def _health(self, body):
        return 200, {"status": "ok"}

    def _create_player(self, body):
        data = read_object(body)
        try:
            name = parse_name(None if data is None else data.get("name"))
        except InvalidName as invalid:
            return error(400, str(invalid))
        player, token = self._players.create(name)
        return 201, {"playerId": player.id, "token": token,
                     "name": player.name}

    def _create(self, body):
        # No lock needed: nobody else knows the new id yet.
        return 201, _game_view(self._store.create())

    def _show(self, body, game_id):
        with self._store.open(game_id) as game:
            if game is None:
                return error(404, UNKNOWN_GAME)
            return 200, _game_view(game)

    def _guess(self, body, game_id):
        with self._store.open(game_id) as game:
            if game is None:
                return error(404, UNKNOWN_GAME)
            if game.status != IN_PROGRESS:
                return error(409, GAME_OVER)
            data = read_object(body)
            if data is None:
                return error(400, UNREADABLE)
            try:
                guess = rules.parse_guess(data.get("guess"))
            except rules.InvalidGuess as invalid:
                return error(400, str(invalid))
            feedback = game.add_guess(guess)
            return 200, _guess_view(game, feedback)
