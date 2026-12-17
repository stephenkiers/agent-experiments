"""HTTP routing: turns requests into calls on `Club` and replies with JSON."""

import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from .service import ApiError

MAX_BODY = 1_000_000
_TRUE = {"1", "true", "yes"}


def _flag(query, name):
    return query.get(name, [""])[0].lower() in _TRUE


# (method, path pattern, needs login, handler(club, actor, ids, body, query, session))
ROUTES = [
    ("GET", r"/health", False, lambda c, a, ids, b, q, s: {"status": "ok"}),
    ("POST", r"/login/request", False, lambda c, a, ids, b, q, s: c.request_login(b)),
    ("POST", r"/login", False, lambda c, a, ids, b, q, s: c.login(b)),
    ("POST", r"/logout", True, lambda c, a, ids, b, q, s: c.logout(s)),
    ("GET", r"/me", True, lambda c, a, ids, b, q, s: c.get_member(a, a["id"])),

    ("GET", r"/members", True,
     lambda c, a, ids, b, q, s: c.list_members(a, _flag(q, "include_removed"))),
    ("POST", r"/members", True, lambda c, a, ids, b, q, s: (201, c.add_member(a, b))),
    ("POST", r"/members/import", True, lambda c, a, ids, b, q, s: c.import_members(a, b)),
    ("GET", r"/members/(\d+)", True, lambda c, a, ids, b, q, s: c.get_member(a, *ids)),
    ("PATCH", r"/members/(\d+)", True,
     lambda c, a, ids, b, q, s: c.update_member(a, *ids, b)),
    ("DELETE", r"/members/(\d+)", True, lambda c, a, ids, b, q, s: c.remove_member(a, *ids)),

    ("GET", r"/trips", True,
     lambda c, a, ids, b, q, s: c.list_trips(a, _flag(q, "include_past"))),
    ("POST", r"/trips", True, lambda c, a, ids, b, q, s: (201, c.create_trip(a, b))),
    ("GET", r"/trips/(\d+)", True, lambda c, a, ids, b, q, s: c.get_trip(a, *ids)),
    ("PATCH", r"/trips/(\d+)", True, lambda c, a, ids, b, q, s: c.update_trip(a, *ids, b)),
    ("POST", r"/trips/(\d+)/cancel", True, lambda c, a, ids, b, q, s: c.cancel_trip(a, *ids)),
    ("POST", r"/trips/(\d+)/signup", True, lambda c, a, ids, b, q, s: c.signup(a, *ids, b)),
    ("POST", r"/trips/(\d+)/dropout", True, lambda c, a, ids, b, q, s: c.dropout(a, *ids, b)),
    ("POST", r"/trips/(\d+)/accept", True, lambda c, a, ids, b, q, s: c.accept(a, *ids, b)),
]
_COMPILED = [(m, re.compile(p + r"/?"), auth, h) for m, p, auth, h in ROUTES]


def make_handler(club):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "WalkingClub/1.0"

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PATCH(self):
            self._dispatch("PATCH")

        def do_DELETE(self):
            self._dispatch("DELETE")

        def log_message(self, fmt, *args):  # quieter than the default
            sys.stderr.write(f"{self.command} {self.path} -> {args[1] if len(args) > 1 else ''}\n")

        def _reply(self, status, payload):
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ApiError(400, "Bad Content-Length header.") from None
            if length < 0 or length > MAX_BODY:
                raise ApiError(413, "Request body is too large.")
            raw = self.rfile.read(length) if length else b""
            if not raw.strip():
                return {}
            try:
                return json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, "The request body is not valid JSON.") from None

        def _session(self):
            header = self.headers.get("Authorization", "")
            scheme, _, token = header.partition(" ")
            return token.strip() if scheme.lower() == "bearer" else ""

        def _dispatch(self, method):
            try:
                url = urlsplit(self.path)
                route, ids, allowed = None, (), False
                for route_method, pattern, needs_auth, handler in _COMPILED:
                    match = pattern.fullmatch(url.path)
                    if match:
                        allowed = True
                        if route_method == method:
                            route = (needs_auth, handler)
                            ids = tuple(int(g) for g in match.groups())
                            break
                if route is None:
                    raise ApiError(405 if allowed else 404,
                                   "Method not allowed." if allowed else "Not found.")
                body = self._read_body()
                needs_auth, handler = route
                session = self._session()
                actor = club.authenticate(session) if needs_auth else None
                result = handler(club, actor, ids, body, parse_qs(url.query), session)
                status, payload = result if isinstance(result, tuple) else (200, result)
                self._reply(status, payload)
            except ApiError as error:
                self._reply(error.status, {"error": error.message})
            except Exception:  # never leave the caller without an answer
                traceback.print_exc()
                self._reply(500, {"error": "Something went wrong on the server."})

    return Handler
