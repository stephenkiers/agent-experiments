"""JSON over HTTP. Each route maps a method and path to a method on `Club`.

Every call except /health, /login/request and /login needs
`Authorization: Bearer <session>`.
"""

import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .service import ApiError

MAX_BODY = 1_000_000


def _flag(query, name):
    return query.get(name, ["false"])[-1].lower() in ("1", "true", "yes")


# (method, path pattern, needs login, handler(club, actor, ids, body, query, session))
ROUTES = [
    ("GET", r"/health", False, lambda c, a, i, b, q, s: {"ok": True}),
    ("POST", r"/login/request", False, lambda c, a, i, b, q, s: c.request_login(b)),
    ("POST", r"/login", False, lambda c, a, i, b, q, s: c.login(b)),
    ("POST", r"/logout", True, lambda c, a, i, b, q, s: c.logout(s)),
    ("GET", r"/me", True, lambda c, a, i, b, q, s: c.me(a)),

    ("GET", r"/members", True, lambda c, a, i, b, q, s: c.list_members(a, _flag(q, "include_removed"))),
    ("POST", r"/members", True, lambda c, a, i, b, q, s: (201, c.add_member(a, b))),
    ("POST", r"/members/import", True, lambda c, a, i, b, q, s: c.import_members(a, b)),
    ("GET", r"/members/(\d+)", True, lambda c, a, i, b, q, s: c.get_member(a, i[0])),
    ("PATCH", r"/members/(\d+)", True, lambda c, a, i, b, q, s: c.update_member(a, i[0], b)),
    ("DELETE", r"/members/(\d+)", True, lambda c, a, i, b, q, s: c.remove_member(a, i[0])),

    ("GET", r"/trips", True, lambda c, a, i, b, q, s: c.list_trips(a, _flag(q, "include_past"))),
    ("POST", r"/trips", True, lambda c, a, i, b, q, s: (201, c.create_trip(a, b))),
    ("GET", r"/trips/(\d+)", True, lambda c, a, i, b, q, s: c.get_trip(a, i[0])),
    ("PATCH", r"/trips/(\d+)", True, lambda c, a, i, b, q, s: c.update_trip(a, i[0], b)),
    ("POST", r"/trips/(\d+)/cancel", True, lambda c, a, i, b, q, s: c.cancel_trip(a, i[0])),
    ("POST", r"/trips/(\d+)/signup", True, lambda c, a, i, b, q, s: c.signup(a, i[0], b)),
    ("POST", r"/trips/(\d+)/dropout", True, lambda c, a, i, b, q, s: c.dropout(a, i[0], b)),
    ("POST", r"/trips/(\d+)/accept", True, lambda c, a, i, b, q, s: c.accept(a, i[0], b)),
]
ROUTES = [(m, re.compile(p + r"/?\Z"), auth, fn) for m, p, auth, fn in ROUTES]


class Handler(BaseHTTPRequestHandler):
    server_version = "WalkingClub/1.0"
    protocol_version = "HTTP/1.1"
    club = None  # set by make_server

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

    def log_message(self, fmt, *args):
        sys.stderr.write(f"{self.address_string()} {fmt % args}\n")

    def _handle(self, method):
        url = urlsplit(self.path)
        try:
            body = self._read_body()
            route, ids = self._route(method, url.path)
            session = self._session()
            actor = None
            if route[2]:
                if not session:
                    raise ApiError(401, "Please log in.")
                actor = self.club.authenticate(session)
            result = route[3](self.club, actor, ids, body, parse_qs(url.query), session)
            status, payload = result if isinstance(result, tuple) else (200, result)
        except ApiError as e:
            status, payload = e.status, {"error": e.message}
        except Exception:
            traceback.print_exc()
            status, payload = 500, {"error": "Something went wrong on the server."}
        self._reply(status, payload)

    def _route(self, method, path):
        path_matched = False
        for route in ROUTES:
            match = route[1].match(path)
            if match:
                path_matched = True
                if route[0] == method:
                    return route, [int(g) for g in match.groups()]
        if path_matched:
            raise ApiError(405, f"{method} is not allowed here.")
        raise ApiError(404, "Not found.")

    def _session(self):
        header = self.headers.get("Authorization", "")
        if header[:7].lower() == "bearer ":
            return header[7:].strip()
        return None

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError(400, "Bad Content-Length.") from None
        if length > MAX_BODY:
            raise ApiError(413, "Request body is too large.")
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "The request body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise ApiError(400, "The request body must be a JSON object.")
        return body

    def _reply(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def make_server(club, port):
    handler = type("ClubHandler", (Handler,), {"club": club})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server
