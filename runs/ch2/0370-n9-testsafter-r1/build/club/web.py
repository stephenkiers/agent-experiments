"""JSON over HTTP: routing, who may call what, and error replies."""
import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, checks, errors, history, mail, members, stats, trips
from .errors import Refused

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, path, who=MEMBER):
    pattern = re.compile(path.replace("{id}", r"(\d{1,15})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


class Call:
    """What a handler gets: the unit of work, the caller and the request."""

    def __init__(self, ctx, user, session, body, query):
        self.ctx, self.user, self.session = ctx, user, session
        self.body, self.query = body, query

    def subject(self):
        """Who a booking action is for: the caller, or whom an organiser names."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user["id"]
        if not self.user["organiser"]:
            raise Refused(403, "Only organisers can do that for someone else.")
        member = members.get(self.ctx, checks.whole_number(member_id, "member", high=10**15))
        if not member["active"]:
            raise Refused(409, "That person is no longer a member of the club.")
        return member["id"]


@route("GET", "/health", ANYONE)
def health(call):
    return 200, {}


@route("POST", "/login/request", ANYONE)
def login_request(call):
    auth.request_link(call.ctx, call.body.get("email"))
    return 200, {}


@route("POST", "/login", ANYONE)
def login(call):
    return 200, auth.log_in(call.ctx, call.body.get("token"))


@route("POST", "/logout")
def logout(call):
    auth.log_out(call.ctx, call.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(call):
    auth.log_out_everywhere(call.ctx, call.user["id"])
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(call):
    return 200, members.listing(call.ctx)


@route("POST", "/members", ORGANISER)
def add_member(call):
    return 201, members.add(call.ctx, call.user, call.body)


@route("PATCH", "/members/{id}", ORGANISER)
def update_member(call, member_id):
    return 200, members.update(call.ctx, call.user, member_id, call.body)


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(call, member_id):
    members.remove(call.ctx, call.user, member_id)
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def erase_member(call, member_id):
    members.erase(call.ctx, call.user, member_id)
    return 200, {}


@route("GET", "/me/trips")
def my_trips(call):
    return 200, trips.mine(call.ctx, call.user)


@route("GET", "/trips")
def list_trips(call):
    include_past = call.query.get("past", [""])[0].lower() == "true"
    return 200, trips.listing(call.ctx, call.user, include_past)


@route("POST", "/trips", ORGANISER)
def create_trip(call):
    return 201, trips.create(call.ctx, call.user, call.body)


@route("POST", "/trips/{id}/copy", ORGANISER)
def copy_trip(call, trip_id):
    return 201, trips.copy(call.ctx, call.user, trip_id, call.body)


@route("GET", "/trips/{id}")
def show_trip(call, trip_id):
    return 200, trips.detail(call.ctx, call.user, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(call, trip_id):
    trips.update(call.ctx, call.user, trip_id, call.body)
    bookings.run_due(call.ctx)
    return 200, trips.detail(call.ctx, call.user, trip_id)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(call, trip_id):
    trips.cancel(call.ctx, call.user, trip_id, call.body)
    return 200, trips.detail(call.ctx, call.user, trip_id)


@route("POST", "/trips/{id}/reopen", ORGANISER)
def reopen_trip(call, trip_id):
    trips.reopen(call.ctx, call.user, trip_id)
    return 200, trips.detail(call.ctx, call.user, trip_id)


@route("POST", "/trips/{id}/signup")
def sign_up(call, trip_id):
    guest = call.body.get("guest_name")
    if guest is not None:
        guest = checks.text(guest, "guest's name", limit=100)
    return 200, bookings.sign_up(call.ctx, call.user["id"], trip_id, call.subject(), guest)


@route("POST", "/trips/{id}/dropout")
def drop_out(call, trip_id):
    return 200, bookings.drop_out(call.ctx, call.user["id"], trip_id, call.subject())


@route("POST", "/trips/{id}/accept")
def accept(call, trip_id):
    return 200, bookings.accept(call.ctx, call.user["id"], trip_id, call.subject())


@route("DELETE", "/trips/{id}/guest")
def remove_guest(call, trip_id):
    return 200, bookings.remove_guest(call.ctx, call.user["id"], trip_id, call.subject())


@route("GET", "/stats", ORGANISER)
def read_stats(call):
    return 200, stats.summary(call.ctx)


@route("GET", "/log", ORGANISER)
def read_log(call):
    return 200, {"log": history.entries(call.ctx)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(call):
    return 200, {"failures": mail.failures(call.ctx)}


def handle(app, method, target, authorization, raw_body):
    """Carry out one request and return (status, reply)."""
    url = urlsplit(target)
    for wanted, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(url.path)
        if wanted == method and match:
            break
    else:
        raise Refused(404, "There is nothing at that address.")

    body = {}
    if raw_body.strip():
        try:
            body = json.loads(raw_body)
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            raise Refused(400, "We couldn't understand that request.")

    scheme, _, session = (authorization or "").partition(" ")
    session = session.strip() if scheme.lower() == "bearer" else ""

    if handler is health:
        return health(None)
    app.run_due()  # so the request sees everything that is due by now
    with app.work() as ctx:
        user = None
        if who != ANYONE:
            user = auth.signed_in(ctx, session)
            if who == ORGANISER and not user["organiser"]:
                raise Refused(403, "Only organisers can do that.")
        call = Call(ctx, user, session, body, parse_qs(url.query))
        status, reply = handler(call, *map(int, match.groups()))
        if method != "GET":
            bookings.run_due(ctx)  # e.g. a reminder for someone who has just got a place
    if method != "GET":
        app.postman.nudge()
    return status, reply


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _serve(self):
        app = self.server.app
        try:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                raise Refused(400, "That request is too large or malformed.")
            status, reply = handle(app, self.command, self.path,
                                   self.headers.get("Authorization"), self.rfile.read(length))
        except Refused as refusal:
            status, reply = refusal.status, {"message": refusal.message}
        except Exception:
            errors.record(app.data_dir, "A request failed:\n" + traceback.format_exc())
            status, reply = 500, {"message": "Sorry, something went wrong. Please try again."}
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def log_message(self, *args):
        pass  # problems go to errors.log


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port, app):
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
