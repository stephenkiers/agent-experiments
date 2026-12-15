"""The HTTP layer: routes, sign-in, status codes and JSON bodies.

Every refusal is `{"message": "..."}` with a 4xx status. The service decides what is allowed;
this module only finds the route, works out who is calling, and reads the body.
"""

import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .errors import ClubError

SERVER_ERROR = "Something went wrong on the server. Please try again later."
TRUE_WORDS = ("1", "true", "yes")


def _flag(query, name):
    return any(value.lower() in TRUE_WORDS for value in query.get(name, []))


# Each route: method, path pattern, needs sign-in, success status, handler.
# A handler gets (club, actor_id, path_numbers, body, query) and returns the reply body.
ROUTES = [
    ("GET", "/health", False, 200,
     lambda club, actor, nums, body, query: {"status": "ok"}),
    ("POST", "/login/request", False, 200,
     lambda club, actor, nums, body, query: club.request_login(body.get("email"))),
    ("POST", "/login", False, 200,
     lambda club, actor, nums, body, query: club.login(body.get("token"))),

    ("GET", "/members", True, 200,
     lambda club, actor, nums, body, query: club.list_members(actor)),
    ("POST", "/members", True, 201,
     lambda club, actor, nums, body, query: club.add_member(actor, body)),
    ("PATCH", r"/members/(\d+)", True, 200,
     lambda club, actor, nums, body, query: club.update_member(actor, nums[0], body)),
    ("DELETE", r"/members/(\d+)", True, 200,
     lambda club, actor, nums, body, query: club.remove_member(actor, nums[0])),

    ("GET", "/trips", True, 200,
     lambda club, actor, nums, body, query: club.list_trips(actor, _flag(query, "past"))),
    ("POST", "/trips", True, 201,
     lambda club, actor, nums, body, query: club.create_trip(actor, body)),
    ("GET", r"/trips/(\d+)", True, 200,
     lambda club, actor, nums, body, query: club.get_trip(actor, nums[0])),
    ("PATCH", r"/trips/(\d+)", True, 200,
     lambda club, actor, nums, body, query: club.update_trip(actor, nums[0], body)),
    ("POST", r"/trips/(\d+)/cancel", True, 200,
     lambda club, actor, nums, body, query: club.cancel_trip(actor, nums[0])),
    ("POST", r"/trips/(\d+)/signup", True, 200,
     lambda club, actor, nums, body, query: club.sign_up(actor, nums[0], body)),
    ("POST", r"/trips/(\d+)/dropout", True, 200,
     lambda club, actor, nums, body, query: club.drop_out(actor, nums[0], body)),
    ("POST", r"/trips/(\d+)/accept", True, 200,
     lambda club, actor, nums, body, query: club.accept(actor, nums[0])),

    ("GET", "/log", True, 200,
     lambda club, actor, nums, body, query: club.audit_log(actor)),
    ("GET", "/mail/failures", True, 200,
     lambda club, actor, nums, body, query: club.mail_failures(actor)),
    ("GET", "/export", True, 200,
     lambda club, actor, nums, body, query: club.export(actor)),
]
COMPILED = [(method, re.compile(pattern), needs_sign_in, status, handler)
            for method, pattern, needs_sign_in, status, handler in ROUTES]


def _find_route(method, path):
    allowed = False
    for route_method, pattern, needs_sign_in, status, handler in COMPILED:
        match = pattern.fullmatch(path)
        if match is None:
            continue
        if route_method == method:
            numbers = [int(group) for group in match.groups()]
            return (needs_sign_in, status, handler, numbers), allowed
        allowed = True
    return None, allowed


def _read_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError:
        raise ClubError(400, "The request body is not valid JSON.") from None
    if not isinstance(body, dict):
        raise ClubError(400, "The request body must be a JSON object.")
    return body


def make_handler(club, auth_mode):
    class Handler(BaseHTTPRequestHandler):
        server_version = "WalkClub"
        sys_version = ""

        def log_message(self, format, *args):  # keep the console for start-up messages and errors
            return

        def do_GET(self):
            self._serve("GET")

        def do_POST(self):
            self._serve("POST")

        def do_PATCH(self):
            self._serve("PATCH")

        def do_DELETE(self):
            self._serve("DELETE")

        def do_PUT(self):  # not offered by any route, so it is answered with a plain 405
            self._serve("PUT")

        def _serve(self, method):
            try:
                status, payload = self._respond(method)
            except ClubError as error:
                status, payload = error.status, {"message": error.message}
            except Exception:
                traceback.print_exc()
                status, payload = 500, {"message": SERVER_ERROR}
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _respond(self, method):
            parts = urlsplit(self.path)
            found, method_allowed = _find_route(method, parts.path)
            if found is None:
                if method_allowed:
                    raise ClubError(405, "That kind of request is not allowed here.")
                raise ClubError(404, "There is no such page here.")
            needs_sign_in, status, handler, numbers = found

            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            actor = self._sign_in() if needs_sign_in else None
            body = _read_body(raw)
            payload = handler(club, actor, numbers, body, parse_qs(parts.query))
            return status, payload

        def _sign_in(self):
            if auth_mode == "header":
                address = self.headers.get("X-Member-Email", "").strip()
                if not address:
                    raise ClubError(401, "Please sign in before using this service.")
                return club.member_for_header(address)
            scheme, _, token = self.headers.get("Authorization", "").partition(" ")
            token = token.strip()
            if scheme.lower() != "bearer" or not token:
                raise ClubError(401, "Please sign in before using this service.")
            return club.member_for_session(token)

    return Handler


def make_server(port, club, auth_mode):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(club, auth_mode))
    server.daemon_threads = True
    return server
