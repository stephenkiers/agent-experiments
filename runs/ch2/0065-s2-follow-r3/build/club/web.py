"""HTTP and JSON plumbing. What the endpoints do is in api.py."""

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from . import api
from .errors import Refused

MAX_BODY_BYTES = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # a stalled client does not keep its thread for ever
    app = None    # set by make_server

    def _serve(self):
        try:
            url = urlsplit(self.path)
            body = self._read_body()
            header = self.headers.get("Authorization", "")
            scheme, _, session = header.partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            query = dict(parse_qsl(url.query))
            status, reply = self.app.run(
                lambda ctx: api.handle(ctx, self.command, url.path, session, body, query))
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Request failed: %s %s", self.command, self.path)
            status, reply = 500, {"error": "Something went wrong on our side"}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length") from None
        if length < 0:
            raise Refused(400, "Bad Content-Length")
        if length > MAX_BODY_BYTES:
            raise Refused(413, "Request is too large")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The body is not valid JSON") from None
        if not isinstance(body, dict):
            raise Refused(400, "The body must be a JSON object")
        return body

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library itself are JSON too."""
        self._reply(code, {"error": message or "Request refused"})

    def log_message(self, format, *args):
        logging.debug(format, *args)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def make_server(app, port):
    handler = type("ClubHandler", (Handler,), {"app": app})
    return Server(("127.0.0.1", port), handler)
