"""HTTP: the routes, JSON in and out, and the refusal format.

Every reply is JSON. A refusal is a 4xx status with a body of the form {"message": "..."}.
"""

import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import NamedTuple
from urllib.parse import parse_qs, urlsplit

from .errors import ApiError

MAX_BODY_BYTES = 1_000_000
SERVER_ERROR = "Something went wrong on the server. Please try again."


class Route(NamedTuple):
    method: str
    pattern: re.Pattern
    call: object  # call(club, actor, body, query, *ids) -> (status, body)
    public: bool


def _route(method, pattern, call, public=False):
    return Route(method, re.compile(pattern), call, public)


# Numbers in the path are passed to the handler as ints, in order.
ROUTES = [
    _route("GET", r"/health", lambda c, a, b, q: c.health(), public=True),
    _route("POST", r"/login/request", lambda c, a, b, q: c.request_login(b), public=True),
    _route("POST", r"/login", lambda c, a, b, q: c.exchange_login(b), public=True),
    _route("POST", r"/members", lambda c, a, b, q: c.add_member(a, b)),
    _route("DELETE", r"/members/(\d+)", lambda c, a, b, q, mid: c.remove_member(a, mid)),
    _route("POST", r"/trips", lambda c, a, b, q: c.create_trip(a, b)),
    _route("GET", r"/trips",
           lambda c, a, b, q: c.list_trips(a, include_past=q.get("past", "") in ("1", "true", "yes"))),
    _route("GET", r"/trips/(\d+)", lambda c, a, b, q, tid: c.get_trip(a, tid)),
    _route("PATCH", r"/trips/(\d+)", lambda c, a, b, q, tid: c.update_trip(a, tid, b)),
    _route("POST", r"/trips/(\d+)/cancel", lambda c, a, b, q, tid: c.cancel_trip(a, tid)),
    _route("POST", r"/trips/(\d+)/signup", lambda c, a, b, q, tid: c.signup(a, tid, b)),
    _route("POST", r"/trips/(\d+)/dropout", lambda c, a, b, q, tid: c.dropout(a, tid, b)),
    _route("POST", r"/trips/(\d+)/accept", lambda c, a, b, q, tid: c.accept(a, tid)),
    _route("GET", r"/export", lambda c, a, b, q: c.export(a)),
    _route("GET", r"/log", lambda c, a, b, q: c.activity_log(a)),
    _route("GET", r"/mail/failures", lambda c, a, b, q: c.mail_failures(a)),
]


def match_route(method, path):
    """Find the route for a method and path. Raises ApiError 404 or 405 if there is none."""
    other_methods = False
    for route in ROUTES:
        match = route.pattern.fullmatch(path)
        if match is None:
            continue
        if route.method == method:
            return route, match
        other_methods = True
    if other_methods:
        raise ApiError(405, "That action is not allowed on this page.")
    raise ApiError(404, "We could not find that page.")


class ClubRequestHandler(BaseHTTPRequestHandler):
    server_version = "WalkingClub"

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

    def log_message(self, format, *args):  # keep the console for the operator's own lines
        pass

    def _dispatch(self, method):
        club = self.server.club
        try:
            parts = urlsplit(self.path)
            path = parts.path.rstrip("/") or "/"
            query = {key: values[-1] for key, values in parse_qs(parts.query).items()}
            route, match = match_route(method, path)
            actor = None if route.public else club.authenticate(self.headers)
            body = self._read_body() if method in ("POST", "PATCH") else {}
            ids = [int(group) for group in match.groups()]
            status, payload = route.call(club, actor, body, query, *ids)
        except ApiError as exc:
            status, payload = exc.status, {"message": exc.message}
        except Exception:
            traceback.print_exc()
            status, payload = 500, {"message": SERVER_ERROR}
        self._send(status, payload)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError as exc:
            raise ApiError(400, "The request has a length we cannot read.") from exc
        if length > MAX_BODY_BYTES:
            raise ApiError(413, "That request is too large for the server to accept.")
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            return {}
        try:
            value = json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise ApiError(400, "The request body must be valid JSON.") from exc
        if not isinstance(value, dict):
            raise ApiError(400, "The request body must be a JSON object.")
        return value

    def _send(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class _Server(ThreadingHTTPServer):
    daemon_threads = True


def make_server(club, port):
    """A server on 127.0.0.1 that answers using club. Raises OSError if the port is taken."""
    server = _Server(("127.0.0.1", port), ClubRequestHandler)
    server.club = club
    return server
