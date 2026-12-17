"""JSON over HTTP: routing, who may call what, and replies.

Register a route with router.add("POST", "/trips/{id}/signup", handler, access).
access is PUBLIC, MEMBER (anyone logged in) or ORGANISER. {name} matches a whole
number, found in request.params. The handler gets a Request and returns the
reply body, or (status, body); or it raises Refusal.

Each handler runs in one database transaction (request.db), together with the
check of who is calling. The reply is sent only after the change is on disk.
Don't call store.transaction() or mailer.flush() inside a handler.
"""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth
from .errors import Refusal

log = logging.getLogger(__name__)

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
MAX_BODY = 1_000_000


class Request:
    def __init__(self, params, query, body, headers):
        self.params = params    # {"id": 3}
        self.query = query      # {"past": "true"}
        self.body = body        # dict, {} if none was sent
        self.headers = headers
        self.db = None          # the open transaction
        self.now = None
        self.member = None      # row from members, unless PUBLIC
        self.session = None     # hash of the bearer token, for logging out


class Router:
    def __init__(self):
        self._routes = []

    def add(self, method, path, handler, access):
        pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[0-9]{1,18})", path)
        self._routes.append((method, re.compile(pattern), handler, access))

    def find(self, method, path):
        for route_method, pattern, handler, access in self._routes:
            match = pattern.fullmatch(path)
            if match and route_method == method:
                return handler, access, {name: int(value) for name, value in match.groupdict().items()}
        raise Refusal("not_found", "There is nothing at that address.")


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw.decode("utf-8"))
        # Rejects lone surrogates ("\ud800"), which could not be stored.
        json.dumps(body, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise Refusal("invalid_input", "The request body is not valid JSON.")
    if not isinstance(body, dict):
        raise Refusal("invalid_input", "The request body must be a JSON object.")
    return body


def serve(app, port):
    """Bind to 127.0.0.1:port and return the server; call serve_forever() on it."""

    class Handler(BaseHTTPRequestHandler):
        timeout = 30  # seconds a client may stall

        def do_GET(self):
            try:
                status, body = self._dispatch()
            except Refusal as e:
                status, body = e.status, {"error": e.code, "message": e.message}
            except Exception:
                log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
                status, body = 500, {"error": "server_error", "message": "Something went wrong on the server."}
            self._reply(status, body)

        do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

        def _read_body(self):
            length = self.headers.get("Content-Length", "0").strip()
            if "Transfer-Encoding" in self.headers or not re.fullmatch("[0-9]{1,9}", length) \
                    or int(length) > MAX_BODY:
                self.close_connection = True
                raise Refusal("invalid_input", "The request body is too large or its length is not given.")
            return self.rfile.read(int(length))

        def _dispatch(self):
            raw = self._read_body()
            url = urlsplit(self.path)
            handler, access, params = app.router.find(self.command, url.path)
            query = {name: values[-1] for name, values in parse_qs(url.query).items()}
            request = Request(params, query, None, self.headers)
            with app.store.transaction() as db:
                request.db, request.now = db, app.clock.now()
                if access != PUBLIC:
                    request.member, request.session = auth.identify(db, app.auth_mode, self.headers, request.now)
                    if access == ORGANISER and not request.member["organiser"]:
                        raise Refusal("not_allowed", "Only organisers can do that.")
                request.body = _parse_body(raw)
                result = handler(request)
            if self.command != "GET":
                app.mailer.flush()
            return result if isinstance(result, tuple) else (200, result)

        def _reply(self, status, body):
            data = json.dumps(body).encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
            except OSError:
                pass  # the caller has gone; any change is already saved

        def send_error(self, code, message=None, explain=None):
            """Errors found by the standard library (bad request line and so on)."""
            self.close_connection = True
            self._reply(code, {"error": "invalid_input", "message": message or "Bad request."})

        def log_message(self, format, *args):
            pass  # request lines are not logged; they may carry tokens

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 128  # many people booking at once

    return Server(("127.0.0.1", port), Handler)
