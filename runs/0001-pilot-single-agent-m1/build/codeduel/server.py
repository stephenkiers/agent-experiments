"""HTTP layer: routing, JSON in and out, and error status codes."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .game import GameFinished, GameNotFound, GameStore
from .rules import InvalidGuess

MAX_BODY_BYTES = 10_000


class BadRequest(ValueError):
    pass


def health(store, read_body):
    return 200, {"status": "ok"}


def create_game(store, read_body):
    read_body(optional=True)
    return 201, store.create()


def get_game(store, read_body, game_id):
    return 200, store.state(game_id)


def post_guess(store, read_body, game_id):
    store.state(game_id)  # an unknown game is a 404 whatever the body holds
    body = read_body()
    # A missing "guess" is passed on as None so a finished game still gives 409.
    return 200, store.guess(game_id, body.get("guess"))


ROUTES = (
    ("GET", re.compile(r"/health"), health),
    ("POST", re.compile(r"/games"), create_game),
    ("GET", re.compile(r"/games/([^/]+)"), get_game),
    ("POST", re.compile(r"/games/([^/]+)/guesses"), post_guess),
)

ERROR_STATUS = {
    BadRequest: 400,
    InvalidGuess: 400,
    GameNotFound: 404,
    GameFinished: 409,
}


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; stops a stalled client holding a thread for ever

    def do_GET(self):
        self._dispatch()

    def do_POST(self):
        self._dispatch()

    def _dispatch(self):
        path = self.path.split("?", 1)[0]
        for method, pattern, action in ROUTES:
            match = pattern.fullmatch(path)
            if method == self.command and match:
                break
        else:
            self._send(404, {"error": "not found"})
            return
        try:
            status, payload = action(self.server.store, self._read_body, *match.groups())
        except tuple(ERROR_STATUS) as error:
            status, payload = ERROR_STATUS[type(error)], {"error": str(error)}
        self._send(status, payload)

    def _read_body(self, optional=False):
        """Return the request body as a JSON object."""
        length = self.headers.get("Content-Length", "0")
        if not (length.isascii() and length.isdigit()) or int(length) > MAX_BODY_BYTES:
            raise BadRequest("invalid or too large Content-Length")
        raw = self.rfile.read(int(length))
        if optional and not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise BadRequest("body must be valid JSON") from None
        if not isinstance(body, dict):
            raise BadRequest("body must be a JSON object")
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
        # Keep the standard library's own errors (e.g. PUT) in JSON too.
        self._send(code, {"error": message or self.responses[code][0]})


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # many players may connect at once

    def __init__(self, address, store):
        super().__init__(address, Handler)
        self.store = store


def create_server(address, store=None):
    return Server(address, store or GameStore())
