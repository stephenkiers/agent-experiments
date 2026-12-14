"""JSON over HTTP."""

import json
import logging
import socketserver
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from .errors import Refused

MAX_BODY = 64 * 1024


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)

    def server_bind(self):
        # Skip HTTPServer's reverse DNS lookup, which can stall start-up.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def do_GET(self):
        self._serve()

    do_POST = do_PATCH = do_DELETE = do_PUT = do_GET

    def _serve(self):
        try:
            url = urlsplit(self.path)
            if self.command == "GET" and url.path == "/health":
                status, reply = 200, {"ok": True}
            else:
                body = self._body()
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                status, reply = self.server.app.handle(
                    self.command,
                    url.path,
                    dict(parse_qsl(url.query)),
                    session.strip() if scheme.lower() == "bearer" else "",
                    body,
                )
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("request failed")
            status, reply = 500, {"error": "something went wrong on our side"}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "bad Content-Length") from None
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "that request is too big")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "the request body is not valid JSON") from None
        if not isinstance(body, dict):
            raise Refused(400, "the request body must be a JSON object")
        return body

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)
