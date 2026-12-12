"""HTTP layer: routing, JSON in and out, and mapping errors to status codes."""

import json
import socketserver
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import rules
from .accounts import AccountStore
from .duel import DuelStore
from .game import GameStore
from .players import PlayerStore
from .routes import ERRORS, ROUTES, Request
from .storage import Database

MAX_BODY_BYTES = 10_000


class BadRequest(Exception):
    pass


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # seconds; stops a stalled client from holding a thread

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def _handle(self):
        try:
            status, payload = self._dispatch(self._read_body())
        except BadRequest as error:
            status, payload = HTTPStatus.BAD_REQUEST, {"error": str(error)}
        except tuple(ERRORS) as error:
            status, message = ERRORS[type(error)]
            payload = {"error": message or str(error)}
        self._send(status, payload)

    def _dispatch(self, body):
        path = urlsplit(self.path).path
        for method, pattern, action in ROUTES:
            match = pattern.fullmatch(path)
            if match and method == self.command:
                request = Request(self.server, self.headers, body)
                return action(request, *match.groups())
        return HTTPStatus.NOT_FOUND, {"error": "There is nothing here."}

    def _read_body(self):
        header = self.headers.get("Content-Length", "0")
        if not (header.isascii() and header.isdigit()) or int(header) > MAX_BODY_BYTES:
            raise BadRequest("That message is too big or broken.")
        return self.rfile.read(int(header))

    def _send(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        # Used by the base class (e.g. unsupported method); keep it JSON.
        self._send(code, {"error": message or HTTPStatus(code).phrase})


class Server(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, data_dir, new_secret):
        self.database = Database(data_dir)
        self.games = GameStore(self.database, new_secret)
        self.players = PlayerStore(self.database)
        self.accounts = AccountStore(self.database, self.players)
        self.duels = DuelStore(self.database, self.players)
        super().__init__(address, Handler)

    def server_bind(self):
        # Skip HTTPServer's reverse DNS lookup, which can stall start-up.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def server_close(self):
        super().server_close()
        self.database.close()


def create_server(host, port, data_dir, new_secret=rules.new_secret):
    return Server((host, port), data_dir, new_secret)
