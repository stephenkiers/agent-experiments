"""JSON over HTTP: routing, authentication and error replies.

All the rules live in service.Club; this module only translates between
HTTP requests and Club method calls.
"""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .service import ApiError

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024

# (method, path pattern, handler name, needs login)
ROUTES = [
    ("GET", r"/health", "health", False),
    ("POST", r"/login/request", "login_request", False),
    ("POST", r"/login", "login", False),
    ("POST", r"/logout", "logout", True),
    ("GET", r"/me", "me", True),
    ("GET", r"/members", "list_members", True),
    ("POST", r"/members", "add_member", True),
    ("DELETE", r"/members/(\d+)", "remove_member", True),
    ("GET", r"/trips", "list_trips", True),
    ("POST", r"/trips", "create_trip", True),
    ("GET", r"/trips/(\d+)", "get_trip", True),
    ("PATCH", r"/trips/(\d+)", "update_trip", True),
    ("POST", r"/trips/(\d+)/cancel", "cancel_trip", True),
    ("POST", r"/trips/(\d+)/signup", "signup", True),
    ("POST", r"/trips/(\d+)/dropout", "dropout", True),
]
ROUTES = [(m, re.compile(p + r"/?"), h, a) for m, p, h, a in ROUTES]


class Api:
    """One method per route. Each returns (status, reply body)."""

    def __init__(self, club):
        self.club = club

    def health(self, req):
        return 200, {"ok": True}

    def login_request(self, req):
        self.club.request_login(req.body)
        return 200, {"ok": True, "message": "If that address belongs to a member, a login link is on its way."}

    def login(self, req):
        return 200, self.club.login(req.body)

    def logout(self, req):
        self.club.logout(req.session)
        return 200, {"ok": True}

    def me(self, req):
        return 200, self.club.member_view(req.user)

    def list_members(self, req):
        return 200, self.club.list_members(req.user)

    def add_member(self, req):
        return 201, self.club.add_member(req.user, req.body)

    def remove_member(self, req, member_id):
        self.club.remove_member(req.user, int(member_id))
        return 200, {"ok": True}

    def list_trips(self, req):
        return 200, self.club.list_trips(req.user)

    def create_trip(self, req):
        return 201, self.club.create_trip(req.user, req.body)

    def get_trip(self, req, trip_id):
        return 200, self.club.get_trip(req.user, int(trip_id))

    def update_trip(self, req, trip_id):
        self.club.update_trip(req.user, int(trip_id), req.body)
        return 200, self.club.get_trip(req.user, int(trip_id))

    def cancel_trip(self, req, trip_id):
        self.club.cancel_trip(req.user, int(trip_id))
        return 200, {"ok": True}

    def signup(self, req, trip_id):
        return 200, self.club.signup(req.user, int(trip_id))

    def dropout(self, req, trip_id):
        self.club.dropout(req.user, int(trip_id))
        return 200, {"ok": True}


class Request:
    def __init__(self, body, session=None, user=None):
        self.body = body
        self.session = session
        self.user = user


def make_handler(api):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "WalkingClub/1"

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def do_PATCH(self):
            self._handle("PATCH")

        def do_DELETE(self):
            self._handle("DELETE")

        def do_PUT(self):
            self._handle("PUT")

        def _handle(self, method):
            try:
                # Always consume the body first so a refused request never
                # leaves unread bytes on a kept-alive connection.
                raw = self._read_raw_body()
                status, reply = self._dispatch(method, raw)
            except ApiError as e:
                status, reply = e.status, {"error": e.code, "message": e.message}
            except Exception:
                log.exception("error handling %s %s", method, self.path)
                status, reply = 500, {"error": "internal", "message": "something went wrong"}
            self._send(status, reply)

        def _dispatch(self, method, raw):
            path = self.path.split("?", 1)[0]
            allowed = False
            for route_method, pattern, name, needs_login in ROUTES:
                match = pattern.fullmatch(path)
                if not match:
                    continue
                if route_method != method:
                    allowed = True
                    continue
                req = Request(self._parse_body(raw))
                if needs_login:
                    req.session = self._bearer()
                    req.user = api.club.authenticate(req.session)
                return getattr(api, name)(req, *match.groups())
            if allowed:
                raise ApiError(405, "method_not_allowed", "%s is not allowed here" % method)
            raise ApiError(404, "not_found", "no such endpoint")

        def _bearer(self):
            header = self.headers.get("Authorization", "")
            scheme, _, token = header.partition(" ")
            if scheme.lower() != "bearer" or not token.strip():
                raise ApiError(401, "unauthorised", "log in first")
            return token.strip()

        def _read_raw_body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY:
                self.close_connection = True
                raise ApiError(413 if length > 0 else 400, "bad_body", "missing, invalid or too large request body")
            return self.rfile.read(length) if length else b""

        @staticmethod
        def _parse_body(raw):
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, "bad_json", "request body must be JSON")
            if not isinstance(body, dict):
                raise ApiError(400, "bad_json", "request body must be a JSON object")
            return body

        def _send(self, status, reply):
            data = json.dumps(reply).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt, *args):
            log.info("%s %s", self.address_string(), fmt % args)

    return Handler


def make_server(host, port, club):
    server = ThreadingHTTPServer((host, port), make_handler(Api(club)))
    server.daemon_threads = True
    return server
