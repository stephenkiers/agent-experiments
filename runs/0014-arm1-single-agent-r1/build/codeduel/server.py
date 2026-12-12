"""The HTTP layer."""

import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import api

MAX_BODY_BYTES = 10_000
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; frees the thread if a client stops sending

    def do_GET(self):
        self._respond()

    def do_POST(self):
        self._respond()

    def _respond(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY_BYTES:
            self.send_error(400, "That message is too big or could not be read.")
            return
        body = self.rfile.read(length)
        path = urlsplit(self.path).path
        authorization = self.headers.get("Authorization")
        response = api.handle(self.server.app, self.command, path, body, authorization)
        self._send_json(*response)

    def _send_json(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too, not HTML."""
        self._send_json(code, {"error": message or self.responses[code][0]})


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # many players may connect at once

    def __init__(self, address, app):
        super().__init__(address, Handler)
        self.app = app


def main():
    port = int(os.environ.get("PORT") or 8000)
    app = api.App(os.environ.get("DATA_DIR") or DEFAULT_DATA_DIR)
    with Server(("0.0.0.0", port), app) as server:
        print(f"Code Duel is listening on port {port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
