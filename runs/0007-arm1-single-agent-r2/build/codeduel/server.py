"""HTTP layer: routing, JSON in and out, and error replies."""

import json
import re
import socketserver
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .duel import DuelConflict, DuelNotFound, DuelStore, NotInDuel
from .game import GameFinished, GameNotFound, GameStore
from .players import InvalidName, PlayerStore
from .rules import InvalidGuess

MAX_BODY_BYTES = 10_000
MAX_DISCARD_BYTES = 1_000_000


class BadRequest(Exception):
    pass


class Unauthorized(Exception):
    pass


def read_field(body, name):
    """One field of a JSON body, or None if it is missing or unreadable.

    None is passed on, so that an unknown or finished game or duel is reported
    ahead of a bad body.
    """
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return None
    return data.get(name) if isinstance(data, dict) else None


def health(server, body):
    return 200, {"status": "ok"}


def create_game(server, body):
    return 201, server.games.create()


def get_game(server, body, game_id):
    return 200, server.games.get(game_id)


def post_guess(server, body, game_id):
    return 200, server.games.guess(game_id, read_field(body, "guess"))


def create_player(server, body):
    player, token = server.players.create(read_field(body, "name"))
    return 201, {"playerId": player.id, "token": token, "name": player.name}


# The actions below need a token; they are also given the player who holds it.

def create_duel(server, body, player):
    return 201, server.duels.create(player)


def get_lobby(server, body, player):
    return 200, server.duels.lobby()


def get_duel(server, body, player, duel_id):
    return 200, server.duels.get(duel_id, player)


def join_duel(server, body, player, duel_id):
    return 200, server.duels.join(duel_id, player)


def post_secret(server, body, player, duel_id):
    return 200, server.duels.set_secret(duel_id, player, read_field(body, "secret"))


def post_duel_guess(server, body, player, duel_id):
    return 200, server.duels.guess(duel_id, player, read_field(body, "guess"))


PUBLIC_ROUTES = [
    ("GET", re.compile(r"/health"), health),
    ("POST", re.compile(r"/games"), create_game),
    ("GET", re.compile(r"/games/([^/]+)"), get_game),
    ("POST", re.compile(r"/games/([^/]+)/guesses"), post_guess),
    ("POST", re.compile(r"/players"), create_player),
]

PLAYER_ROUTES = [
    ("POST", re.compile(r"/duels"), create_duel),
    ("GET", re.compile(r"/lobby"), get_lobby),
    ("GET", re.compile(r"/duels/([^/]+)"), get_duel),
    ("POST", re.compile(r"/duels/([^/]+)/join"), join_duel),
    ("POST", re.compile(r"/duels/([^/]+)/secret"), post_secret),
    ("POST", re.compile(r"/duels/([^/]+)/guesses"), post_duel_guess),
]

# Domain errors: the status to send, and the message (None: use the error's own).
ERRORS = {
    BadRequest: (400, "Sorry, we could not read that."),
    InvalidGuess: (400, None),
    InvalidName: (400, None),
    Unauthorized: (401, "Please pick a name first."),
    NotInDuel: (403, "This is not your duel."),
    GameNotFound: (404, "We could not find that game."),
    DuelNotFound: (404, "We could not find that duel."),
    GameFinished: (409, "This game is over. Start a new one!"),
    DuelConflict: (409, None),
}


def find_route(routes, method, path):
    for route_method, pattern, action in routes:
        match = pattern.fullmatch(path)
        if match and route_method == method:
            return action, match.groups()
    return None


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds, so a stalled client cannot hold a thread forever

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def _handle(self):
        try:
            status, reply = self._dispatch(self._read_body())
        except tuple(ERRORS) as error:
            status, message = ERRORS[type(error)]
            reply = {"error": message or str(error)}
        self._send(status, reply)

    def _dispatch(self, body):
        path = urlsplit(self.path).path
        route = find_route(PUBLIC_ROUTES, self.command, path)
        if route:
            action, args = route
            return action(self.server, body, *args)
        route = find_route(PLAYER_ROUTES, self.command, path)
        if route:
            action, args = route
            return action(self.server, body, self._player(), *args)
        return 404, {"error": "There is nothing here."}

    def _player(self):
        scheme, _, token = self.headers.get("Authorization", "").partition(" ")
        player = self.server.players.find(token.strip()) if scheme.lower() == "bearer" else None
        if player is None:
            raise Unauthorized
        return player

    def _read_body(self):
        length = self.headers.get("Content-Length", "0").strip()
        if not (length.isascii() and length.isdigit()):
            raise BadRequest
        length = int(length)
        if length > MAX_BODY_BYTES:
            self._discard(min(length, MAX_DISCARD_BYTES))
            raise BadRequest
        return self.rfile.read(length)

    def _discard(self, remaining):
        """Read an unwanted body, so the client can finish sending it and
        still receive our reply."""
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, MAX_BODY_BYTES))
            if not chunk:
                return
            remaining -= len(chunk)

    def _send(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Keep the standard library's own errors in JSON too."""
        self._send(code, {"error": "Sorry, we cannot do that."})


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # many children may connect at once

    def __init__(self, address, games):
        self.games = games
        self.players = PlayerStore()
        self.duels = DuelStore()
        super().__init__(address, Handler)

    def server_bind(self):
        # Skip HTTPServer's host name lookup, which can be slow to start up.
        socketserver.TCPServer.server_bind(self)


def create_server(host, port, games=None):
    return Server((host, port), games or GameStore())
