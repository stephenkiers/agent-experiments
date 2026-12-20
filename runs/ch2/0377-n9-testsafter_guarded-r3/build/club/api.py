"""The JSON-over-HTTP layer: routing, who may call what, and error replies."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, trips
from .errors import Refused, invalid, not_found

log = logging.getLogger("club")

MAX_BODY = 64 * 1024
ROUTES = []  # (method, path pattern, who, handler)


def route(method, path, who="member"):
    """`who` is "anyone" (no login), "member" or "organiser"."""
    def register(handler):
        pattern = re.compile(path.replace("{id}", r"(\d+)"))
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


class Call:
    def __init__(self, app, body, query, session, me):
        self.app, self.body, self.query, self.session, self.me = app, body, query, session, me

    def subject(self):
        """The member a booking call is about: the caller, or for organisers `member_id`."""
        member_id = self.body.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == self.me["id"]):
            return self.me
        if not self.me["organiser"]:
            raise Refused(403, "not_allowed", "Only organisers can do that for someone else.")
        member = members.get(self.app, member_id)
        if not member["active"]:
            raise Refused(409, "member_removed", "That person is no longer a member.")
        return member


@route("GET", "/health", "anyone")
def health(call):
    return 200, {}


@route("POST", "/login/request", "anyone")
def login_request(call):
    auth.request_link(call.app, call.body)
    return 200, {}


@route("POST", "/login", "anyone")
def login(call):
    return 200, auth.log_in(call.app, call.body)


@route("POST", "/logout")
def logout(call):
    auth.log_out(call.app, call.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(call):
    auth.log_out_everywhere(call.app, call.me["id"])
    return 200, {}


@route("GET", "/members", "organiser")
def list_members(call):
    return 200, {"members": members.listing(call.app)}


@route("POST", "/members", "organiser")
def add_member(call):
    return 201, {"id": members.add(call.app, call.me, call.body)}


@route("PATCH", "/members/{id}", "organiser")
def change_member(call, member_id):
    members.change(call.app, call.me, member_id, call.body)
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(call, member_id):
    members.remove(call.app, call.me, member_id)
    return 200, {}


@route("GET", "/me/trips")
def my_trips(call):
    return 200, {"trips": trips.booked_by(call.app, call.me)}


@route("GET", "/trips")
def list_trips(call):
    past = call.query.get("past") == ["true"]
    return 200, {"trips": trips.listing(call.app, call.me, past)}


@route("POST", "/trips", "organiser")
def create_trip(call):
    return 201, {"id": trips.create(call.app, call.me, call.body)}


@route("GET", "/trips/{id}")
def show_trip(call, trip_id):
    return 200, trips.detail(call.app, trip_id, call.me)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(call, trip_id):
    trips.change(call.app, call.me, trip_id, call.body)
    return 200, {}


@route("POST", "/trips/{id}/copy", "organiser")
def copy_trip(call, trip_id):
    return 201, {"id": trips.copy(call.app, call.me, trip_id, call.body)}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(call, trip_id):
    trips.cancel(call.app, call.me, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/reopen", "organiser")
def reopen_trip(call, trip_id):
    trips.reopen(call.app, call.me, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def sign_up(call, trip_id):
    return 200, bookings.sign_up(call.app, call.me, call.subject(), trip_id,
                                 call.body.get("guest_name"))


@route("POST", "/trips/{id}/dropout")
def drop_out(call, trip_id):
    return 200, bookings.drop_out(call.app, call.me, call.subject(), trip_id)


@route("POST", "/trips/{id}/accept")
def accept(call, trip_id):
    return 200, bookings.accept(call.app, call.me, call.subject(), trip_id)


@route("DELETE", "/trips/{id}/guest")
def remove_guest(call, trip_id):
    return 200, bookings.remove_guest(call.app, call.me, call.subject(), trip_id)


@route("GET", "/stats", "organiser")
def stats(call):
    return 200, trips.stats(call.app)


@route("GET", "/log", "organiser")
def read_log(call):
    return 200, {"log": members.history(call.app)}


@route("GET", "/mail/failures", "organiser")
def mail_failures(call):
    return 200, {"failures": call.app.mailer.failures()}


def dispatch(app, method, target, session, body):
    url = urlsplit(target)
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(url.path)
        if route_method != method or not match:
            continue
        with app.transaction():
            me = None if who == "anyone" else auth.member_for_session(app, session)
            if who == "organiser" and not me["organiser"]:
                raise Refused(403, "not_allowed", "Only organisers can do that.")
            call = Call(app, body, parse_qs(url.query), session, me)
            result = handler(call, *map(int, match.groups()))
            if method != "GET":
                bookings.run_timed_work(app)  # e.g. a reminder that is now due
        return result
    raise not_found("page")


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise invalid("Bad Content-Length.")
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "too_large", "That request is too large.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise invalid("The body is not valid JSON.")
        if not isinstance(body, dict):
            raise invalid("The body must be a JSON object.")
        return body

    def _handle(self):
        try:
            scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            status, reply = dispatch(
                self.server.app, self.command, self.path, session, self._body())
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.code, "message": refusal.message}
        except Exception:
            log.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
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


def make_server(app, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.app = app
    return server
