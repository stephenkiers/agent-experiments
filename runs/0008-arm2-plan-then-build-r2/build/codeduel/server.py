"""Adapter between http.server and the API: bytes in, bytes out."""

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import api

MAX_BODY_BYTES = 4096


class Handler(BaseHTTPRequestHandler):
    # protocol_version stays HTTP/1.0: one request per connection, so unread
    # body bytes can never be mistaken for the next request.
    default_request_version = "HTTP/1.0"  # so errors always have a status line
    timeout = 10  # seconds; a stalled client must not hold a thread for ever

    def do_GET(self):
        self._answer()

    do_POST = do_PUT = do_PATCH = do_DELETE = do_GET

    def send_error(self, code, message=None, explain=None):
        """Make the library's own errors JSON instead of HTML."""
        short, _ = self.responses.get(code, ("Error", ""))
        self._send(code, {"error": message or short})

    def _answer(self):
        length = self.headers.get("Content-Length", "0").strip()
        # The length check also keeps int() away from absurdly long numbers.
        if not (length.isascii() and length.isdigit() and len(length) <= 10
                and int(length) <= MAX_BODY_BYTES):
            self._send(*api.error(400, "That request is too big or broken."))
            return
        body = self.rfile.read(int(length))
        try:
            code, payload = api.handle(
                self.server.stores, self.command, self.path, body,
                self.headers.get("Authorization"))
        except Exception:
            logging.exception("Request failed")
            code, payload = api.error(500, "Something went wrong. Please try again.")
        self._send(code, payload)

    def _send(self, code, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # the default of 5 refuses bursts of players

    def __init__(self, address, stores):
        self.stores = stores
        super().__init__(address, Handler)
