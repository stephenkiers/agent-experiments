"""JSON over HTTP. Each route maps to one method of service.Club.

Refused calls reply {"error": "<code>", "message": "<plain sentence>"} with a 4xx status.
"""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .errors import ApiError, invalid, not_found

log = logging.getLogger(__name__)

MAX_BODY = 1_000_000

# (method, path pattern, handler name, needs a logged-in caller)
ROUTES = [
    ("GET", r"/health", "health", False),
    ("POST", r"/login/request", "login_request", False),
    ("POST", r"/login", "login", False),
    ("POST", r"/logout", "logout", True),
    ("POST", r"/logout/all", "logout_all", True),
    ("GET", r"/members", "list_members", True),
    ("POST", r"/members", "add_member", True),
    ("GET", r"/members/me", "me", True),
    ("PATCH", r"/members/me", "update_me", True),
    ("PATCH", r"/members/(\d+)", "update_member", True),
    ("DELETE", r"/members/(\d+)", "switch_off", True),
    ("POST", r"/members/(\d+)/erase", "erase", True),
    ("GET", r"/trips", "list_trips", True),
    ("POST", r"/trips", "create_trip", True),
    ("GET", r"/trips/(\d+)", "get_trip", True),
    ("PATCH", r"/trips/(\d+)", "update_trip", True),
    ("POST", r"/trips/(\d+)/cancel", "cancel_trip", True),
    ("POST", r"/trips/(\d+)/signup", "signup", True),
    ("POST", r"/trips/(\d+)/dropout", "dropout", True),
    ("POST", r"/trips/(\d+)/accept", "accept", True),
    ("DELETE", r"/trips/(\d+)/guest", "remove_guest", True),
    ("GET", r"/log", "read_log", True),
    ("GET", r"/mail/failures", "mail_failures", True),
    ("GET", r"/export", "export", True),
]
_COMPILED = [(m, re.compile(p + r"/?"), h, a) for m, p, h, a in ROUTES]


class Request:
    def __init__(self, caller, body, query, bearer, ids):
        self.caller = caller      # member id of the logged-in caller, or None
        self.body = body          # dict
        self.query = query        # dict of str -> str
        self.bearer = bearer
        self.ids = ids            # ints from the path


def _query_flag(query, name):
    return query.get(name, "").strip().lower() in ("1", "true", "yes")


def _query_int(query, name):
    value = query.get(name)
    if value is None:
        return None
    if not value.isdigit():
        raise invalid(f"{name} must be a number.")
    return int(value)


class Api:
    def __init__(self, club, mailer):
        self.club = club
        self.mailer = mailer

    # -- handlers: each returns (status, body) --

    def health(self, r):
        return 200, {"ok": True}

    def login_request(self, r):
        self.club.request_login(r.body)
        return 200, {"message": "If that address belongs to a member, a login link is on its way."}

    def login(self, r):
        return 200, self.club.login(r.body)

    def logout(self, r):
        return 200, self.club.logout(r.bearer)

    def logout_all(self, r):
        return 200, self.club.logout_all(r.caller)

    def list_members(self, r):
        return 200, self.club.list_members(r.caller)

    def add_member(self, r):
        return 201, self.club.add_member(r.caller, r.body)

    def me(self, r):
        return 200, self.club.me(r.caller)

    def update_me(self, r):
        return 200, self.club.update_me(r.caller, r.body)

    def update_member(self, r):
        return 200, self.club.update_member(r.caller, r.ids[0], r.body)

    def switch_off(self, r):
        return 200, self.club.switch_off(r.caller, r.ids[0])

    def erase(self, r):
        return 200, self.club.erase(r.caller, r.ids[0])

    def list_trips(self, r):
        return 200, self.club.list_trips(r.caller, _query_flag(r.query, "past"))

    def create_trip(self, r):
        return 201, self.club.create_trip(r.caller, r.body)

    def get_trip(self, r):
        return 200, self.club.get_trip(r.caller, r.ids[0])

    def update_trip(self, r):
        return 200, self.club.update_trip(r.caller, r.ids[0], r.body)

    def cancel_trip(self, r):
        return 200, self.club.cancel_trip(r.caller, r.ids[0])

    def signup(self, r):
        return 200, self.club.signup(r.caller, r.ids[0], r.body)

    def dropout(self, r):
        return 200, self.club.dropout(r.caller, r.ids[0], r.body)

    def accept(self, r):
        return 200, self.club.accept(r.caller, r.ids[0], r.body)

    def remove_guest(self, r):
        return 200, self.club.remove_guest(r.caller, r.ids[0], r.body)

    def read_log(self, r):
        return 200, self.club.read_log(r.caller, _query_int(r.query, "member_id"),
                                       _query_int(r.query, "trip_id"))

    def mail_failures(self, r):
        return 200, self.club.mail_failures(r.caller)

    def export(self, r):
        return 200, self.club.export(r.caller)

    # -- dispatch --

    def handle(self, method, raw_path, headers, raw_body):
        parts = urlsplit(raw_path)
        for route_method, pattern, handler, needs_caller in _COMPILED:
            match = pattern.fullmatch(parts.path)
            if match and route_method == method:
                break
        else:
            raise not_found("There is no such address.")

        body = {}
        if raw_body.strip():
            try:
                body = json.loads(raw_body)
            except ValueError:
                raise invalid("The request body must be JSON.") from None
            if not isinstance(body, dict):
                raise invalid("The request body must be a JSON object.")

        auth = headers.get("Authorization", "")
        bearer = auth[7:].strip() if auth[:7].lower() == "bearer " else None
        caller = None
        if needs_caller:
            caller = self.club.authenticate(bearer, headers.get("X-Member-Email"))

        query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
        request = Request(caller, body, query, bearer, [int(g) for g in match.groups()])
        status, reply = getattr(self, handler)(request)
        if method != "GET":
            # Send this call's email before replying, so it is out when the caller looks.
            self.mailer.deliver_due()
        return status, reply


def make_handler(api):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "ClubTrips/1"

        def _serve(self, method):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if length > MAX_BODY:
                    self.close_connection = True
                    raise ApiError(413, "invalid_input", "The request is too large.")
                raw_body = self.rfile.read(length).decode("utf-8", "replace") if length else ""
                status, reply = api.handle(method, self.path, self.headers, raw_body)
            except ApiError as e:
                status, reply = e.status, {"error": e.code, "message": e.message}
            except Exception:
                log.exception("unexpected error handling %s %s", method, self.path)
                status, reply = 500, {"error": "server_error",
                                      "message": "Something went wrong. Please try again."}
            data = json.dumps(reply).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._serve("GET")

        def do_POST(self):
            self._serve("POST")

        def do_PATCH(self):
            self._serve("PATCH")

        def do_DELETE(self):
            self._serve("DELETE")

        def do_PUT(self):
            self._serve("PUT")

        def log_message(self, fmt, *args):
            log.info("%s %s", self.address_string(), fmt % args)

    return Handler


def make_server(api, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api))
    server.daemon_threads = True
    return server
