"""The HTTP and JSON layer: routes, who may call them, and error replies."""

import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, booking, members, trips
from .errors import Refused, bad

MAX_BODY = 64 * 1024
log = logging.getLogger("club")
ROUTES = []


def route(method, path, who="member"):
    """who: 'anyone' (no login), 'member' (any login) or 'organiser'."""
    pattern = re.compile("^" + path.replace("{id}", r"(\d{1,15})") + "$")

    def register(function):
        ROUTES.append((method, pattern, who, function))
        return function

    return register


class Request:
    def __init__(self, app, conn, now, body, query, session, user):
        self.app, self.conn, self.now = app, conn, now
        self.body, self.query, self.session, self.user = body, query, session, user

    def target_member(self):
        """The member acted for: the caller, or for organisers `member_id`."""
        member_id = self.body.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == self.user["id"]):
            return self.user["id"]
        if not self.user["organiser"]:
            raise Refused("not_allowed", "Only organisers can act for someone else.")
        if type(member_id) is not int or not 0 < member_id < 2**63:
            raise bad("member_id must be a member's id.")
        if not members.get(self.conn, member_id)["active"]:
            raise Refused("not_found", "That person is no longer a member.")
        return member_id


@route("GET", "/health", "anyone")
def health(r):
    return 200, {}


@route("POST", "/login/request", "anyone")
def login_request(r):
    auth.request_link(r.app, r.conn, r.body.get("email"), r.now)
    return 200, {}


@route("POST", "/login", "anyone")
def login(r):
    return 200, auth.log_in(r.app, r.conn, r.body.get("token"), r.now)


@route("POST", "/logout")
def logout(r):
    auth.log_out(r.conn, r.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(r):
    auth.log_out_everywhere(r.conn, r.user["id"])
    return 200, {}


@route("GET", "/me")
def me(r):
    u = r.user
    return 200, {"member_id": u["id"], "name": u["name"], "email": u["email"],
                 "phone": u["phone"], "organiser": bool(u["organiser"])}


@route("GET", "/me/trips")
def my_trips(r):
    return 200, {"trips": trips.booked(r.app, r.conn, r.user["id"], r.now)}


@route("GET", "/members", "organiser")
def list_members(r):
    return 200, {"members": members.listing(r.conn)}


@route("POST", "/members", "organiser")
def add_member(r):
    return 201, {"id": members.add(r.app, r.conn, r.body, r.user["id"], r.now)}


@route("PATCH", "/members/{id}")
def change_member(r, member_id):
    members.change(r.app, r.conn, member_id, r.body, r.user, r.now)
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(r, member_id):
    members.remove(r.app, r.conn, member_id, r.user["id"], r.now)
    return 200, {}


@route("POST", "/members/{id}/erase", "organiser")
def erase_member(r, member_id):
    members.erase(r.app, r.conn, member_id, r.user["id"], r.now)
    return 200, {}


@route("GET", "/trips")
def list_trips(r):
    past = r.query.get("past", [""])[0].lower() == "true"
    return 200, {"trips": trips.listing(r.app, r.conn, r.user, past, r.now)}


@route("POST", "/trips", "organiser")
def create_trip(r):
    return 201, {"id": trips.create(r.app, r.conn, r.body, r.user["id"], r.now)}


@route("GET", "/trips/{id}")
def show_trip(r, trip_id):
    trip = booking.get_trip(r.conn, trip_id)
    return 200, trips.show(r.app, r.conn, trip, r.user, r.now, detail=True)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(r, trip_id):
    trips.change(r.app, r.conn, trip_id, r.body, r.user["id"], r.now)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(r, trip_id):
    trips.cancel(r.app, r.conn, trip_id, r.body.get("reason"), r.user["id"], r.now)
    return 200, {}


@route("POST", "/trips/{id}/reopen", "organiser")
def reopen_trip(r, trip_id):
    trips.reopen(r.app, r.conn, trip_id, r.user["id"], r.now)
    return 200, {}


@route("POST", "/trips/{id}/copy", "organiser")
def copy_trip(r, trip_id):
    return 201, {"id": trips.copy(r.conn, trip_id, r.body, r.user["id"], r.now)}


@route("POST", "/trips/{id}/signup")
def signup(r, trip_id):
    guest = r.body.get("guest_name")
    if guest is not None:
        guest = members.clean_text(guest, "guest name", required=True, limit=100)
    return 200, booking.sign_up(r.app, r.conn, trip_id, r.target_member(), guest,
                                r.user["id"], r.now)


@route("POST", "/trips/{id}/dropout")
def dropout(r, trip_id):
    guest_only = members.clean_flag(r.body.get("guest_only", False), "guest_only")
    return 200, booking.drop_out(r.app, r.conn, trip_id, r.target_member(), guest_only,
                                 r.user["id"], r.now)


@route("POST", "/trips/{id}/accept")
def accept(r, trip_id):
    return 200, booking.accept(r.app, r.conn, trip_id, r.target_member(), r.user["id"], r.now)


@route("GET", "/stats", "organiser")
def stats(r):
    return 200, trips.stats(r.conn, r.now)


@route("GET", "/log", "organiser")
def read_log(r):
    return 200, {"log": members.log_entries(r.conn)}


@route("GET", "/mail/failures", "organiser")
def mail_failures(r):
    return 200, {"failures": r.app.mailer.failures(r.conn)}


def handle(app, method, target, session, body):
    """Find the route, check the caller and run it. Returns (status, reply)."""
    url = urlsplit(target)
    for route_method, pattern, who, function in ROUTES:
        match = pattern.match(url.path)
        if route_method == method and match:
            break
    else:
        raise Refused("not_found", "There is nothing at that address.")
    if function is health:
        return 200, {}
    ids = [int(group) for group in match.groups()]

    def operation(conn, now):
        user = None
        if who != "anyone":
            user = auth.member_for(conn, session, now)
            if who == "organiser" and not user["organiser"]:
                raise Refused("not_allowed", "Only organisers can do that.")
        request = Request(app, conn, now, body, parse_qs(url.query), session, user)
        return function(request, *ids)

    return app.run(operation)


def make_server(app, port):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def respond(self):
            try:
                auth_header = self.headers.get("Authorization", "")
                scheme, _, session = auth_header.partition(" ")
                session = session.strip() if scheme.lower() == "bearer" else ""
                status, reply = handle(app, self.command, self.path, session, self.read_body())
            except Refused as refusal:
                status = refusal.status
                reply = {"error": refusal.code, "message": refusal.message}
            except Exception:
                log.exception("Request failed: %s %s", self.command, urlsplit(self.path).path)
                status = 500
                reply = {"error": "server_error", "message": "Something went wrong."}
            data = json.dumps(reply).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def read_body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise bad("Bad Content-Length.") from None
            if not 0 <= length <= MAX_BODY:
                raise bad("The request is too large.")
            raw = self.rfile.read(length)
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw)
                json.dumps(body, ensure_ascii=False).encode("utf-8")  # no lone surrogates
            except (ValueError, RecursionError):
                raise bad("The request body is not valid JSON.") from None
            if not isinstance(body, dict):
                raise bad("The request body must be a JSON object.")
            return body

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = respond

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(app):
    try:
        port = int(os.environ["PORT"])
    except (KeyError, ValueError):
        raise SystemExit("Cannot start: set PORT to the port number to listen on")
    server = make_server(app, port)
    app.tick()
    app.start_background()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
