"""The HTTP layer: turns requests into calls on the stores."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import duels, games, players, rules

MAX_BODY_BYTES = 10_000


class BadRequest(ValueError):
    pass


class Unauthorized(Exception):
    pass


def health(app, body):
    return 200, {"status": "ok"}


def create_game(app, body):
    return 201, app.games.create()


def get_game(app, body, game_id):
    return 200, app.games.state(game_id)


def make_guess(app, body, game_id):
    return 200, app.games.guess(game_id, body.get("guess"))


def create_player(app, body):
    player, token = app.players.create(body.get("name"))
    return 201, {**player.public(), "token": token}


# The actions below need a known player, who is passed in after the body.

def create_duel(app, body, player):
    return 201, app.duels.create(player)


def get_lobby(app, body, player):
    return 200, {"duels": app.duels.lobby()}


def get_duel(app, body, player, duel_id):
    return 200, app.duels.state(duel_id, player)


def join_duel(app, body, player, duel_id):
    return 200, app.duels.join(duel_id, player)


def set_secret(app, body, player, duel_id):
    return 200, app.duels.set_secret(duel_id, player, body.get("secret"))


def make_duel_guess(app, body, player, duel_id):
    return 200, app.duels.guess(duel_id, player, body.get("guess"))


PUBLIC = False
PLAYERS_ONLY = True

ROUTES = (
    ("GET", re.compile(r"/health"), PUBLIC, health),
    ("POST", re.compile(r"/games"), PUBLIC, create_game),
    ("GET", re.compile(r"/games/([^/]+)"), PUBLIC, get_game),
    ("POST", re.compile(r"/games/([^/]+)/guesses"), PUBLIC, make_guess),
    ("POST", re.compile(r"/players"), PUBLIC, create_player),
    ("POST", re.compile(r"/duels"), PLAYERS_ONLY, create_duel),
    ("GET", re.compile(r"/lobby"), PLAYERS_ONLY, get_lobby),
    ("GET", re.compile(r"/duels/([^/]+)"), PLAYERS_ONLY, get_duel),
    ("POST", re.compile(r"/duels/([^/]+)/join"), PLAYERS_ONLY, join_duel),
    ("POST", re.compile(r"/duels/([^/]+)/secret"), PLAYERS_ONLY, set_secret),
    ("POST", re.compile(r"/duels/([^/]+)/guesses"), PLAYERS_ONLY, make_duel_guess),
)

ERRORS = {
    BadRequest: (400, "We could not read that. Try again."),
    rules.InvalidCode: (400, None),  # None: use the exception's message
    players.InvalidName: (400, None),
    Unauthorized: (401, "We do not know who you are. Pick a name again."),
    duels.NotYourDuel: (403, "This is not your duel."),
    games.UnknownGame: (404, "We cannot find that game."),
    duels.UnknownDuel: (404, "We cannot find that duel."),
    games.GameOver: (409, "This game is over. Start a new one."),
    duels.Conflict: (409, None),
}


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; stops a stalled client holding a thread

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def _handle(self):
        try:
            status, payload = self._dispatch()
        except tuple(ERRORS) as error:
            status, message = ERRORS[type(error)]
            payload = {"error": message or str(error)}
        self._send(status, payload)

    def _dispatch(self):
        # Read the body first, so it is consumed even when the request fails.
        raw = self._read_body()
        path = urlsplit(self.path).path
        for method, pattern, players_only, action in ROUTES:
            match = pattern.fullmatch(path)
            if match and method == self.command:
                # Check who is asking before looking at what they sent.
                who = [self._player()] if players_only else []
                body = self._parse_body(raw)
                return action(self.server, body, *who, *match.groups())
        return 404, {"error": "There is nothing here."}

    def _player(self):
        scheme, _, token = self.headers.get("Authorization", "").partition(" ")
        player = self.server.players.find(token.strip())
        if scheme.lower() != "bearer" or player is None:
            raise Unauthorized
        return player

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise BadRequest from None
        if not 0 <= length <= MAX_BODY_BYTES:
            raise BadRequest
        return self.rfile.read(length)

    @staticmethod
    def _parse_body(raw):
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise BadRequest from None
        if not isinstance(body, dict):
            raise BadRequest
        return body

    def _send(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        # Errors raised by the standard library are JSON too, not HTML.
        self._send(code, {"error": message or self.responses[code][0]})


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # many children may connect at once

    def __init__(self, address, game_store=None):
        super().__init__(address, Handler)
        self.games = game_store or games.GameStore()
        self.players = players.PlayerStore()
        self.duels = duels.DuelStore()
