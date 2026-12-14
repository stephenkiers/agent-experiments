"""JSON over HTTP: which call does what, and who may make it."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import journal
from .errors import Refused, bad
from .members import NOT_LOGGED_IN
from .validate import boolean, text

MAX_BODY = 64 * 1024

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who):
    def register(handler):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"([0-9]{1,15})")), who, handler))
        return handler
    return register


class Call:
    """What a handler is given."""

    def __init__(self, app, body, query, now, session=None, user=None):
        self.app, self.body, self.query, self.now = app, body, query, now
        self.session, self.user = session, user

    def target(self):
        """The member a sign-up, drop-out or acceptance is for."""
        member_id = self.body.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == self.user["id"]):
            return self.user["id"]
        if not self.user["organiser"]:
            raise Refused("Only an organiser can do that for someone else.", 403)
        if type(member_id) is not int or not 0 < member_id < 2**62:
            raise bad("member_id must be a member's number.")
        self.app.members.get(member_id)
        return member_id


@route("GET", "/health", ANYONE)
def health(call):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(call):
    call.app.members.request_link(call.body.get("email"), call.now)
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", ANYONE)
def login(call):
    return 200, call.app.members.log_in(call.body.get("token"), call.now)


@route("POST", "/logout", MEMBER)
def logout(call):
    call.app.members.sign_out(call.session)
    return 200, {}


@route("POST", "/logout/all", MEMBER)
def logout_all(call):
    call.app.members.sign_out_everywhere(call.user["id"])
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(call):
    return 200, {"members": call.app.members.listing()}


@route("POST", "/members", ORGANISER)
def add_member(call):
    return 201, {"id": call.app.members.add(call.body, call.user["id"], call.now)}


@route("PATCH", "/members/{id}", ORGANISER)
def change_member(call, member_id):
    call.app.members.change(member_id, call.body, call.user["id"], call.now)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def switch_off_member(call, member_id):
    call.app.members.switch_off(member_id, call.user["id"], call.now)
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def erase_member(call, member_id):
    call.app.members.erase(member_id, call.user["id"], call.now)
    return 200, {}


@route("POST", "/trips", ORGANISER)
def create_trip(call):
    return 201, {"id": call.app.trips.create(call.body, call.user["id"], call.now)}


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(call, trip_id):
    call.app.trips.change(trip_id, call.body, call.user["id"], call.now)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(call, trip_id):
    call.app.trips.cancel(trip_id, call.user["id"], call.now)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(call):
    past = any(call.query.get(name, [""])[0].lower() in ("1", "true", "yes") for name in ("past", "include_past"))
    return 200, {"trips": call.app.trips.listing(call.user, call.now, past)}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(call, trip_id):
    return 200, call.app.trips.show(trip_id, call.user)


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(call, trip_id):
    member_id = call.target()
    call.app.members.active(member_id)
    # Leaving guest_name out changes nothing; null or "" removes the guest.
    change_guest = "guest_name" in call.body
    guest = text(call.body.get("guest_name"), "guest's name", required=False, limit=100) or None
    return 200, call.app.bookings.sign_up(trip_id, member_id, call.user["id"], call.now, change_guest, guest)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(call, trip_id):
    member_id = call.target()
    if boolean(call.body.get("guest_only", False), "guest_only"):
        booking = call.app.bookings.booking(trip_id, member_id)
        if booking is None or not booking["guest_name"]:
            raise Refused("There is no guest to remove.")
        call.app.bookings.sign_up(trip_id, member_id, call.user["id"], call.now, change_guest=True)
    else:
        call.app.bookings.drop_out(trip_id, member_id, call.user["id"], call.now)
    return 200, {}


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(call, trip_id):
    member_id = call.target()
    call.app.members.active(member_id)
    return 200, call.app.bookings.accept(trip_id, member_id, call.user["id"], call.now)


@route("GET", "/log", ORGANISER)
def read_log(call):
    return 200, {"log": journal.entries(call.app.db)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(call):
    return 200, {"failures": call.app.mailbox.failures()}


def dispatch(app, method, target, headers, raw_body):
    """(status, reply) for one request."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    found = [(m, match, who, handler) for m, pattern, who, handler in ROUTES
             if (match := pattern.fullmatch(path))]
    if not found:
        return 404, {"error": "There is nothing at that address."}
    chosen = [entry for entry in found if entry[0] == method]
    if not chosen:
        return 405, {"error": "That cannot be done at this address."}
    _, match, who, handler = chosen[0]

    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        return 400, {"error": "The request is not valid JSON."}
    if not isinstance(body, dict):
        return 400, {"error": "The request must be a JSON object."}

    try:
        # Catch up on timed work first, and keep it even if this call is refused.
        with app.db.transaction():
            now = app.clock.now()
            app.bookings.run_due(now)
        with app.db.transaction():
            call = Call(app, body, parse_qs(url.query), now)
            if who != ANYONE:
                scheme, _, session = headers.get("Authorization", "").partition(" ")
                if scheme.lower() != "bearer" or not session.strip():
                    raise Refused(NOT_LOGGED_IN, 401)
                call.session = session.strip()
                call.user = app.members.signed_in(call.session, now)
                if who == ORGANISER and not call.user["organiser"]:
                    raise Refused("Only organisers can do that.", 403)
            reply = handler(call, *(int(group) for group in match.groups()))
        return reply
    except Refused as refusal:
        return refusal.status, {"error": str(refusal)}


def make_server(app, port):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _handle(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= MAX_BODY:
                    return self._reply(413, {"error": "The request is too large."})
                raw = self.rfile.read(length)
                status, reply = dispatch(app, self.command, self.path, self.headers, raw)
                if self.command != "GET":
                    app.delivery.flush()
            except ValueError:
                logging.exception("bad request")
                status, reply = 400, {"error": "The request could not be understood."}
            except Exception:
                logging.exception("error handling %s %s", self.command, urlsplit(self.path).path)
                status, reply = 500, {"error": "Something went wrong. Please try again."}
            self._reply(status, reply)

        def _reply(self, status, reply):
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

        def log_message(self, format, *args):
            pass

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64

    return Server(("127.0.0.1", port), Handler)
