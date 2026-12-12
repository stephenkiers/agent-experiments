"""HTTP only: sockets, headers, reading the body and writing JSON."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from codeduel import api

MAX_BODY_BYTES = 10_000


class Server(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, app):
        super().__init__(address, Handler)
        self.app = app


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds, so that a stalled client does not hold a thread
    # Without this, a malformed request line is answered with no status line.
    default_request_version = "HTTP/1.0"

    def do_GET(self):
        self._respond()

    def do_POST(self):
        self._respond()

    def send_error(self, code, message=None, explain=None):
        """Make the standard library's own errors JSON too."""
        if message is None:
            message = self.responses.get(code, ("error",))[0]
        self._send_json(code, {"error": message})

    def _respond(self):
        length = self._content_length()
        if length is None:
            self.send_error(400, "bad or unsupported request body length")
            return
        body = self.rfile.read(length)
        authorization = self.headers.get("Authorization")
        self._send_json(*api.handle(
            self.server.app, self.command, self.path, body, authorization))

    def _content_length(self):
        """Return the number of body bytes to read, or None to refuse."""
        if "Transfer-Encoding" in self.headers:
            return None
        value = self.headers.get("Content-Length", "0").strip()
        if not (value.isascii() and value.isdigit()):
            return None
        # Compare the number of digits first: int() rejects very long strings.
        digits = value.lstrip("0") or "0"
        if len(digits) > len(str(MAX_BODY_BYTES)) or int(digits) > MAX_BODY_BYTES:
            return None
        return int(digits)

    def _send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)


def create_server(port, app, host="127.0.0.1") -> Server:
    return Server((host, port), app)
