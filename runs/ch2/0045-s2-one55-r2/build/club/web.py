"""HTTP and JSON; no club rules live here."""

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from .errors import Refused

MAX_BODY = 64 * 1024


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30  # a client that stalls does not hold a thread for ever

        def handle_request(self):
            try:
                url = urlsplit(self.path)
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                status, reply = app.dispatch(
                    self.command, url.path, dict(parse_qsl(url.query)),
                    session.strip() if scheme.lower() == "bearer" else None,
                    self.read_body())
            except Refused as refusal:
                status, reply = refusal.status, {"error": refusal.message}
            except Exception:
                logging.exception("Request failed: %s %s", self.command, self.path)
                status, reply = 500, {"error": "something went wrong on our side"}
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = handle_request

        def read_body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise Refused(400, "bad Content-Length") from None
            if not 0 <= length <= MAX_BODY:
                raise Refused(413, "request body too large")
            if length == 0:
                return {}
            try:
                body = json.loads(self.rfile.read(length))
            except (ValueError, RecursionError):
                raise Refused(400, "the request body is not valid JSON") from None
            if not isinstance(body, dict):
                raise Refused(400, "the request body must be a JSON object")
            return body

        def log_message(self, format, *args):
            logging.info("%s %s", self.address_string(), format % args)

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def make_server(app, port):
    return Server(("127.0.0.1", port), make_handler(app))
