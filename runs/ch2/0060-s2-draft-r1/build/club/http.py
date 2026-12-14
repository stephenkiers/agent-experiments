"""The HTTP layer: reads requests off the socket and writes JSON replies."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import api

LARGEST_BODY = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # a stalled client does not hold a thread for ever

    def _serve(self):
        if self.headers.get("Transfer-Encoding"):
            self.send_error(411, "Send the request body with a Content-Length.")
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= LARGEST_BODY:
            self._reply(413 if length > 0 else 400, {"error": "The request body is not acceptable."})
            return
        body = self.rfile.read(length)
        self._reply(*api.handle(
            self.server.app, self.command, self.path,
            self.headers.get("Authorization"), body))

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def _reply(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too."""
        self.close_connection = True
        self._reply(code, {"error": message or "The request could not be read."})

    def log_message(self, format, *args):
        # Method, path and status only: never headers or bodies, which hold secrets.
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), format % args))


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)
