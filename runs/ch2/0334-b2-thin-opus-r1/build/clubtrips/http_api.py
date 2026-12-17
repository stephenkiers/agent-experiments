"""JSON over HTTP: routing, authentication and error replies. No rules live here."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .club import ApiError

log = logging.getLogger(__name__)

MAX_BODY = 1_000_000


def _flag(query, *names):
    return any(query.get(name, [""])[0].lower() in ("1", "true", "yes") for name in names)


# Each route: (method, path pattern, needs login, handler(club, actor_id, params, body, query)).
# Handlers return (status, reply).
ROUTES = [
    ("GET", r"/health", False, lambda c, a, p, b, q: (200, {"ok": True})),

    ("POST", r"/login/request", False, lambda c, a, p, b, q: (200, c.request_login(b))),
    ("POST", r"/login", False, lambda c, a, p, b, q: (200, c.login(b))),
    ("POST", r"/logout", True, None),  # handled specially: needs the session token itself
    ("GET", r"/me", True, lambda c, a, p, b, q: (200, c.me(a))),

    ("GET", r"/members", True,
     lambda c, a, p, b, q: (200, c.list_members(a, _flag(q, "include_removed")))),
    ("POST", r"/members", True, lambda c, a, p, b, q: (201, c.add_member(a, b))),
    ("POST", r"/members/import", True, lambda c, a, p, b, q: (200, c.import_members(a, b))),
    ("GET", r"/members/(\d+)", True, lambda c, a, p, b, q: (200, c.get_member(a, p[0]))),
    ("PATCH", r"/members/(\d+)", True, lambda c, a, p, b, q: (200, c.update_member(a, p[0], b))),
    ("DELETE", r"/members/(\d+)", True, lambda c, a, p, b, q: (200, c.remove_member(a, p[0]))),

    ("GET", r"/trips", True,
     lambda c, a, p, b, q: (200, c.list_trips(a, _flag(q, "include_past", "past")))),
    ("POST", r"/trips", True, lambda c, a, p, b, q: (201, c.create_trip(a, b))),
    ("GET", r"/trips/(\d+)", True, lambda c, a, p, b, q: (200, c.get_trip(a, p[0]))),
    ("PATCH", r"/trips/(\d+)", True, lambda c, a, p, b, q: (200, c.update_trip(a, p[0], b))),
    ("POST", r"/trips/(\d+)/cancel", True, lambda c, a, p, b, q: (200, c.cancel_trip(a, p[0]))),
    ("POST", r"/trips/(\d+)/signup", True, lambda c, a, p, b, q: (200, c.signup(a, p[0], b))),
    ("POST", r"/trips/(\d+)/dropout", True, lambda c, a, p, b, q: (200, c.dropout(a, p[0], b))),
    ("POST", r"/trips/(\d+)/accept", True, lambda c, a, p, b, q: (200, c.accept(a, p[0], b))),
]
_COMPILED = [(method, re.compile(pattern + r"/?\Z"), auth, handler)
             for method, pattern, auth, handler in ROUTES]


class Handler(BaseHTTPRequestHandler):
    club = None  # set by make_server
    server_version = "ClubTrips/1.0"
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PATCH(self):
        self._dispatch("PATCH")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def do_PUT(self):
        self._dispatch("PUT")

    def log_message(self, fmt, *args):
        log.debug("%s %s", self.address_string(), fmt % args)

    def _reply(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ApiError(413, "Request body is too large")
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "Request body must be JSON") from None
        if not isinstance(body, dict):
            raise ApiError(400, "Request body must be a JSON object")
        return body

    def _session(self):
        header = self.headers.get("Authorization", "")
        scheme, _, token = header.partition(" ")
        return token.strip() if scheme.lower() == "bearer" else ""

    def _dispatch(self, method):
        try:
            url = urlsplit(self.path)
            body = self._read_body()
            path_matched = False
            for route_method, pattern, auth, handler in _COMPILED:
                match = pattern.match(url.path)
                if not match:
                    continue
                path_matched = True
                if route_method != method:
                    continue
                actor_id = self.club.authenticate(self._session()) if auth else None
                if handler is None:  # /logout
                    status, reply = 200, self.club.logout(self._session())
                else:
                    status, reply = handler(self.club, actor_id, match.groups(), body,
                                            parse_qs(url.query))
                self._reply(status, reply)
                return
            if path_matched:
                raise ApiError(405, "Method not allowed")
            raise ApiError(404, "Not found")
        except ApiError as error:
            self._reply(error.status, {"error": error.message})
        except Exception:  # noqa: BLE001 - keep the server up and tell the caller
            log.exception("Unexpected error handling %s %s", method, self.path)
            self._reply(500, {"error": "Something went wrong on the server"})


def make_handler(club):
    """A request handler class bound to one Club."""
    return type("BoundHandler", (Handler,), {"club": club})


def make_server(club, host, port):
    server = ThreadingHTTPServer((host, port), make_handler(club))
    server.daemon_threads = True
    return server
