"""Thin adapter from http.server to the api."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY_BYTES = 64 * 1024


class Server(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, api):
        self.api = api
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    # The default protocol, HTTP/1.0, gives one request per connection.
    timeout = 10

    def _handle(self):
        body = self._read_body()
        if body is None:
            self._send(400, {"error": "bad request body"})
            return
        try:
            status, payload = self.server.api.handle(
                self.command, self.path, body, self.headers.get("Authorization"))
        except Exception:
            logging.exception("unexpected error")
            status, payload = 500, {"error": "internal error"}
        self._send(status, payload)

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _handle

    def _read_body(self):
        """Return the request body, or None if it cannot be accepted."""
        if "Transfer-Encoding" in self.headers:
            return None
        header = self.headers.get("Content-Length")
        if header is None:
            return b""
        if not re.fullmatch(r"[0-9]{1,10}", header.strip()):
            return None
        length = int(header)
        if length > MAX_BODY_BYTES:
            return None
        body = self.rfile.read(length)
        return body if len(body) == length else None

    def _send(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Keep the library's own errors in JSON rather than HTML."""
        self._send(code, {"error": message or self.responses[code][0]})
