"""HTTP transport on http.server."""

import json
import socket
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import api

MAX_BODY_BYTES = 10 * 1024


class Server(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, state):
        self.state = state
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # seconds, so an incomplete request cannot hold a thread

    def _serve(self):
        try:
            length = self._content_length()
            if length is None:
                self._send(*api.error(400, "The request has a bad or too large size."))
                return
            body = self.rfile.read(length)
            response = api.handle(self.server.state, self.command, self.path, body,
                                  self.headers.get("Authorization"))
        except socket.timeout:
            self.close_connection = True
            return
        except Exception:
            self.log_error("Unexpected error", exc_info=True)
            response = api.error(500, "Something went wrong. Please try again.")
        self._send(*response)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _serve

    def _content_length(self):
        """The body size, 0 if not given, or None if it is not acceptable."""
        value = self.headers.get("Content-Length")
        if value is None:
            return 0
        value = value.strip()
        if not (value.isascii() and value.isdigit()) or len(value) > 10:
            return None
        length = int(value)
        return length if length <= MAX_BODY_BYTES else None

    def log_error(self, format, *args, exc_info=False):
        super().log_error(format, *args)
        if exc_info:
            traceback.print_exc()

    def send_error(self, code, message=None, explain=None):
        """Make the errors raised by http.server itself JSON too."""
        # A request line that cannot be parsed leaves the version at 0.9,
        # which would drop the status line and headers.
        if self.request_version == "HTTP/0.9":
            self.request_version = self.protocol_version
        self.close_connection = True
        self._send(*api.error(int(code), message or self.responses[code][0]))

    def _send(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)
