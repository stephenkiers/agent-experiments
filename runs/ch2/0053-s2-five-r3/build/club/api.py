"""HTTP and JSON: routing, who may call what, and error replies."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, trips
from .errors import Refused

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []  # (method, path pattern, who may call, handler)


def route(method, path, who=MEMBER):
    def register(handler):
        ROUTES.append((method, re.compile(path.replace("{id}", r"(\d{1,19})")), who, handler))
        return handler

    return register


# Handlers take (tx, request, *ids from the path) and return (status, reply).


@route("GET", "/health", ANYONE)
def health(tx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(tx, request):
    auth.request_link(tx, request.body.get("email"))
    return 200, {}


@route("POST", "/login", ANYONE)
def login(tx, request):
    return 200, auth.log_in(tx, request.body.get("token"))


@route("GET", "/members", ORGANISER)
def list_members(tx, request):
    return 200, {"members": members.everyone(tx)}


@route("POST", "/members", ORGANISER)
def add_member(tx, request):
    return 201, {"id": members.add(tx, request.body)}


@route("PATCH", "/members/{id}")
def update_member(tx, request, member_id):
    members.update(tx, request.member, member_id, request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(tx, request, member_id):
    members.remove(tx, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(tx, request):
    include_past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(tx, request.member, include_past)}


@route("POST", "/trips", ORGANISER)
def create_trip(tx, request):
    return 201, {"id": trips.create(tx, request.member, request.body)}


@route("GET", "/trips/{id}")
def show_trip(tx, request, trip_id):
    return 200, trips.detail(tx, trip_id, request.member)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(tx, request, trip_id):
    trips.update(tx, trip_id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(tx, request, trip_id):
    trips.cancel(tx, trip_id)
    return 200, {}


def subject_of(request):
    """Whose booking this is: the caller's, unless an organiser names a member."""
    member_id = request.body.get("member_id")
    if member_id is None or member_id == request.member["id"]:
        return request.member["id"], False
    if not request.member["organiser"]:
        raise Refused(403, "Only an organiser can do this for someone else")
    return member_id, True


@route("POST", "/trips/{id}/signup")
def sign_up(tx, request, trip_id):
    member_id, on_behalf = subject_of(request)
    return 200, bookings.sign_up(tx, trip_id, member_id, request.body, on_behalf)


@route("POST", "/trips/{id}/dropout")
def drop_out(tx, request, trip_id):
    member_id, on_behalf = subject_of(request)
    bookings.drop_out(tx, trip_id, member_id, on_behalf)
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(tx, request, trip_id):
    member_id, on_behalf = subject_of(request)
    return 200, bookings.accept(tx, trip_id, member_id, on_behalf)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _dispatch(self):
        try:
            status, reply = self._handle()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Request failed")
            status, reply = 500, {"error": "Something went wrong on our side"}
        payload = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _dispatch

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            raise Refused(400, "Bad Content-Length")
        if length > MAX_BODY:
            raise Refused(413, "Request is too large")
        raw = self.rfile.read(length)
        try:
            body = json.loads(raw) if raw.strip() else {}
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not valid JSON") from None
        if not isinstance(body, dict):
            raise Refused(400, "The request body must be a JSON object")
        return body

    def _handle(self):
        url = urlsplit(self.path)
        self.body = self._read_body()  # read before taking the database lock
        self.query = parse_qs(url.query)
        matches = [(m, r.fullmatch(url.path), who, h) for m, r, who, h in ROUTES]
        matches = [entry for entry in matches if entry[1]]
        if not matches:
            raise Refused(404, "No such address")
        for method, match, who, handler in matches:
            if method == self.command:
                break
        else:
            raise Refused(405, "That method isn't allowed here")

        with self.server.database.transaction() as tx:
            if who != ANYONE:
                self.member = auth.member_for_session(tx, self.headers.get("Authorization"))
                if who == ORGANISER and not self.member["organiser"]:
                    raise Refused(403, "Only an organiser can do that")
            return handler(tx, self, *(int(part) for part in match.groups()))


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, database):
        self.database = database
        super().__init__(address, Handler)
