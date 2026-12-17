"""JSON over HTTP: routing, request parsing, replies and refusals.

Features add endpoints with::

    @router.route("GET", "/trips/{id}")
    def get_trip(ctx, id):
        caller = ctx.member()            # 401 unless logged in
        ...
        return {"id": id, ...}           # 200 with this JSON body
        # or: return 201, {"id": new_id}

A ``{name}`` path segment matches a whole number and is passed as an int.
Refuse a call by raising ``ApiError`` (see errors.py). Request bodies must be
a JSON object; an empty body counts as ``{}``.
"""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth
from .errors import ApiError, invalid_input, not_found

log = logging.getLogger(__name__)

MAX_BODY_BYTES = 1_000_000


class Router:
    def __init__(self):
        self._routes = []  # (method, regex, pattern text, handler)

    def route(self, method, pattern):
        regex = re.compile(
            "^" + re.sub(r"\{(\w+)\}", lambda m: rf"(?P<{m.group(1)}>\d+)", pattern) + "$"
        )

        def register(handler):
            for existing_method, _, existing_pattern, _ in self._routes:
                if existing_method == method and existing_pattern == pattern:
                    raise ValueError(f"{method} {pattern} is registered twice")
            self._routes.append((method, regex, pattern, handler))
            return handler

        return register

    def match(self, method, path):
        """Return (handler, params), or raise 404/405 as an ApiError."""
        path_matched = False
        for route_method, regex, _, handler in self._routes:
            found = regex.match(path)
            if not found:
                continue
            path_matched = True
            if route_method == method:
                return handler, {k: int(v) for k, v in found.groupdict().items()}
        if path_matched:
            raise ApiError("not_allowed", f"{path} does not accept {method}.", status=405)
        raise not_found(f"There is no {path} here.")


class Context:
    """One request, as seen by an endpoint handler."""

    def __init__(self, app, method, path, query, headers, raw_body):
        self.app = app
        self.method = method
        self.path = path
        self.query = query
        self.headers = headers
        self._raw_body = raw_body
        self._body = None

    @property
    def body(self):
        """The JSON object sent with the request ({} if none was sent)."""
        if self._body is None:
            self._body = parse_body(self._raw_body)
        return self._body

    def now(self):
        return self.app.clock.now()

    def member(self, state=None):
        """The logged-in caller's member record; raises 401 if not logged in.

        Pass the transaction's working ``state`` when inside one, so the record
        returned is the one that will be saved.
        """
        if state is not None:
            return auth.authenticate(state, self.headers, self.now(), self.app.settings.auth)
        with self.app.store.read() as current:
            return dict(auth.authenticate(current, self.headers, self.now(), self.app.settings.auth))

    def organiser(self, state=None):
        """Like member(), but also refuses (403) anyone who is not an organiser."""
        return auth.require_organiser(self.member(state))

    def session_token(self):
        return auth.bearer_token(self.headers)


def parse_body(raw):
    if not raw or not raw.strip():
        return {}
    try:
        body = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise invalid_input("The request body must be valid JSON.") from None
    if not isinstance(body, dict):
        raise invalid_input("The request body must be a JSON object.")
    return body


def parse_query(query_text):
    return {k: v[-1] for k, v in parse_qs(query_text, keep_blank_values=True).items()}


def make_handler_class(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ClubTrips/1"
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def do_PATCH(self):
            self._handle("PATCH")

        def do_PUT(self):
            self._handle("PUT")

        def do_DELETE(self):
            self._handle("DELETE")

        def _handle(self, method):
            try:
                status, body = self._dispatch(method)
            except ApiError as exc:
                status, body = exc.status, exc.body()
            except Exception:
                log.exception("unexpected error handling %s %s", method, self.path)
                status, body = 500, {"error": "server_error", "message": "Something went wrong on our side."}
            if 200 <= status < 300:
                # Send the mail this change queued before replying, so it has
                # gone (or been recorded as failed) by the time the caller hears.
                try:
                    app.mailer.flush()
                except Exception:
                    log.exception("sending mail after %s %s failed", method, self.path)
            self._reply(status, body)

        def _dispatch(self, method):
            parts = urlsplit(self.path)
            raw = self._read_body()
            handler, params = app.router.match(method, parts.path.rstrip("/") or "/")
            ctx = Context(app, method, parts.path, parse_query(parts.query), self.headers, raw)
            result = handler(ctx, **params)
            if isinstance(result, tuple):
                return result
            return 200, ({} if result is None else result)

        def _read_body(self):
            length_text = self.headers.get("Content-Length")
            if not length_text:
                return b""
            try:
                length = int(length_text)
            except ValueError:
                self.close_connection = True
                raise invalid_input("Content-Length is not a number.") from None
            if length < 0 or length > MAX_BODY_BYTES:
                self.close_connection = True
                raise invalid_input("The request body is too large.")
            return self.rfile.read(length)

        def _reply(self, status, body):
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format, *args):
            log.debug("%s - %s", self.address_string(), format % args)

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(app, host, port):
    return Server((host, port), make_handler_class(app))
