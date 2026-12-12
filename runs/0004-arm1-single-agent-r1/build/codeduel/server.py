"""HTTP plumbing. The routes themselves are in api.py."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .api import Request, dispatch
from .state import State

MAX_BODY_BYTES = 10_000


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; frees the thread if a client stalls

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def _handle(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY_BYTES:
            self.send_error(400, "Bad request size")
            return
        request = Request(self.headers, self.rfile.read(length))
        path = urlsplit(self.path).path
        self._send(*dispatch(self.server.state, self.command, path, request))

    def _send(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """Keep the built-in errors (such as unknown methods) in JSON too."""
        self._send(code, {"error": message or self.responses[code][0]})


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # many children may connect at once


def create_server(host, port):
    server = Server((host, port), Handler)
    server.state = State()
    return server
