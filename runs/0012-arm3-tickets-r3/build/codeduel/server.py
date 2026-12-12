"""HTTP around Api: sockets, headers, body limits, JSON out. No game logic."""
import json
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .api import UNREADABLE, WRONG_METHOD

SERVER_ERROR = "Something went wrong. Please try again."
MAX_BODY = 10_000
MAX_DISCARD = 1_000_000
CHUNK = 65_536


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # The default of 5 is too small for many games at once.
    request_queue_size = 128

    def __init__(self, address, api):
        self.api = api
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    # Applies to the socket, so a stalled client cannot hold a thread for ever.
    timeout = 10

    def _handle(self):
        body = self._read_body()
        if body is None:
            self._reply(400, {"error": UNREADABLE})
            return
        try:
            status, payload = self.server.api.handle(
                self.command, self.path, body,
                self.headers.get("Authorization"))
        except Exception:
            self.log_error("%s", traceback.format_exc())
            status, payload = 500, {"error": SERVER_ERROR}
        self._reply(status, payload)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _handle

    def _read_body(self):
        """The request body, or None if it must be rejected."""
        if "Transfer-Encoding" in self.headers:
            return None
        lengths = {value.strip()
                   for value in self.headers.get_all("Content-Length", ["0"])}
        if len(lengths) != 1:
            return None
        text = lengths.pop()
        if not (text.isascii() and text.isdigit()):
            return None
        length = int(text)
        if length > MAX_BODY:
            self._discard(min(length, MAX_DISCARD))
            return None
        body = self.rfile.read(length)
        return body if len(body) == length else None

    def _discard(self, remaining):
        # Closing with unread data resets the connection and loses the reply.
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, CHUNK))
            if not chunk:
                break
            remaining -= len(chunk)

    def _reply(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """JSON instead of HTML for errors raised by the standard library."""
        self.log_error("code %d, message %s", code, message)
        # A bad request line leaves HTTP/0.9, which would drop the status line.
        if self.request_version == "HTTP/0.9":
            self.request_version = "HTTP/1.0"
        text = WRONG_METHOD if code in (405, 501) else SERVER_ERROR
        self._reply(code, {"error": text})


def make_server(port, api, host="0.0.0.0"):
    """A server that is bound and listening but not yet serving."""
    return Server((host, port), api)
