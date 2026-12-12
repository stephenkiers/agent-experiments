"""HTTP plumbing, PORT and startup. No game rules here."""

import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import duel_api
from .api import handle
from .duel_registry import DuelRegistry
from .players import PlayerRegistry
from .registry import GameRegistry

MAX_BODY = 10000


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # so bursts of connections are not refused

    def __init__(self, address, registry, players, duels):
        # All three are shared by all requests.
        self.registry = registry
        self.players = players
        self.duels = duels
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # seconds, so silent clients do not hold threads

    def do_GET(self):
        self._serve()

    def do_POST(self):
        self._serve()

    def _serve(self):
        length = self._content_length()
        if length is None:
            self.send_error(400, "That request has a bad or too large size.")
            return
        body = self.rfile.read(length)
        try:
            response = duel_api.handle(
                self.server.players,
                self.server.duels,
                self.command,
                self.path,
                body,
                self.headers.get("Authorization"),
            )
            if response is None:
                response = handle(
                    self.server.registry, self.command, self.path, body
                )
            status, payload = response
        except Exception:
            logging.exception("Error handling %s %s", self.command, self.path)
            status, payload = 500, {"error": "Something went wrong."}
        self._send_json(status, payload)

    def _content_length(self):
        """The body length, or None if the header is not acceptable."""
        text = self.headers.get("Content-Length", "0").strip()
        # int() alone would also take "+5", "1_0" and non-ASCII digits.
        if not (text.isascii() and text.isdigit()):
            return None
        try:
            length = int(text)
        except ValueError:  # more digits than int() will convert
            return None
        return length if length <= MAX_BODY else None

    def send_error(self, code, message=None, explain=None):
        """Also used by the standard library, whose own version sends HTML."""
        if message is None:
            message = self.responses.get(code, ("Error",))[0]
        self.log_error("code %d, message %s", code, message)
        self._send_json(code, {"error": message})

    def _send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)


def make_server(port, registry, host="0.0.0.0", players=None, duels=None):
    """A server that is bound but not yet serving. Port 0 picks a free port."""
    if players is None:
        players = PlayerRegistry()
    if duels is None:
        duels = DuelRegistry()
    return Server((host, port), registry, players, duels)


def main():
    text = os.environ.get("PORT")
    if text is None:
        sys.exit("Set PORT to the port to listen on, e.g. PORT=8000 ./run.sh")
    try:
        port = int(text)
    except ValueError:
        port = -1
    if not 0 <= port <= 65535:
        sys.exit(f"PORT must be a number from 0 to 65535, not {text!r}.")
    try:
        with make_server(port, GameRegistry()) as server:
            print(f"Code Duel is listening on port {server.server_port}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
