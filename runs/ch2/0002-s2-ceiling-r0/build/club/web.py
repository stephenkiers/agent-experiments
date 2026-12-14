"""The HTTP side: turns requests into App.handle calls."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 1_000_000


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many people may press "sign up" at once

    def __init__(self, port, app):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _answer(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.send_error(413)
            return
        body = self.rfile.read(length)
        headers = {name.lower(): value for name, value in self.headers.items()}
        self._reply(*self.server.app.handle(self.command, self.path, headers, body))

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _answer

    def send_error(self, code, message=None, explain=None):
        """Errors found by the base class are JSON too."""
        self._reply(code, {"message": "Sorry, we could not handle that request."})

    def _reply(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        pass  # request lines are not worth keeping
