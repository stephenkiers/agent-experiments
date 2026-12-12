"""HTTP transport: sockets, headers, body bytes, JSON out."""

import json
import re
import socket
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import api, duel_api
from .duel_store import DuelStore
from .players import PlayerStore
from .store import GameStore

MAX_BODY = 10_000
TRANSPORT_ERROR = "That request didn't work. Please try again."
SERVER_ERROR = "Something went wrong. Please try again."


class _Server(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, store):
        self.store = store
        self.players = PlayerStore()
        self.duels = DuelStore()
        super().__init__(address, _Handler)


class _Handler(BaseHTTPRequestHandler):
    timeout = 10  # seconds
    # So that even a garbled request line gets a status line and headers back.
    default_request_version = "HTTP/1.0"

    _unread_input = False

    def _handle(self) -> None:
        body = self._read_body()
        if body is None:
            self.send_error(400)
            return
        try:
            response = duel_api.handle(
                self.server.players, self.server.duels, self.command,
                self.path, body, self.headers.get("Authorization"))
            if response is None:  # not a duel route
                response = api.handle(
                    self.server.store, self.command, self.path, body)
            status, payload = response
        except Exception:
            traceback.print_exc(file=sys.stderr)
            status, payload = 500, {"error": SERVER_ERROR}
        self._send_json(status, payload)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _handle

    def _read_body(self):
        """The request body, or None if it cannot or should not be read."""
        if "Transfer-Encoding" in self.headers:
            return None
        lengths = set(self.headers.get_all("Content-Length", ["0"]))
        if len(lengths) != 1:
            return None
        text = lengths.pop().strip()
        if not re.fullmatch(r"[0-9]{1,20}", text) or int(text) > MAX_BODY:
            return None
        body = self.rfile.read(int(text))
        return body if len(body) == int(text) else None

    def send_error(self, code, message=None, explain=None) -> None:
        """Used for our transport errors and the standard library's own."""
        self._unread_input = True
        self._send_json(code, {"error": TRANSPORT_ERROR})

    def _send_json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def finish(self) -> None:
        super().finish()
        if self._unread_input:
            self._discard_input()

    def _discard_input(self) -> None:
        """Read what the client is still sending, within limits.

        Closing a socket with unread input resets the connection, and the
        client may then never see the error reply.
        """
        deadline = time.monotonic() + 2
        remaining = 1_000_000
        try:
            self.connection.shutdown(socket.SHUT_WR)
            self.connection.settimeout(1)
            while remaining > 0 and time.monotonic() < deadline:
                chunk = self.connection.recv(65536)
                if not chunk:
                    break
                remaining -= len(chunk)
        except OSError:
            pass  # the client has gone; nothing left to protect


def make_server(port: int, store=None,
                host: str = "0.0.0.0") -> ThreadingHTTPServer:
    """A server ready for serve_forever(), with its state shared by all requests."""
    return _Server((host, port), GameStore() if store is None else store)
