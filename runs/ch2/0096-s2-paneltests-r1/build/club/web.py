"""JSON over HTTP."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import accounts, bookings, clock, trips
from .context import display_name
from .errors import Refused, StartupError
from .fields import line

log = logging.getLogger("club")
MAX_BODY = 64 * 1024
ROUTES = []  # (method, pattern, who, function)


def route(method, pattern, who="member"):
    """`who` is "anyone", "member" (logged in) or "organiser"."""
    def register(function):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,12})")), who, function))
        return function
    return register


class Request:
    def __init__(self, ctx, body, query, session):
        self.ctx, self.body, self.query, self.session = ctx, body, query, session

    def subject(self):
        """Who a booking call is about: the caller, or for organisers `member_id`."""
        actor = self.ctx.actor
        member_id = self.body.get("member_id")
        if member_id is None:
            return actor["id"]
        if type(member_id) is not int:
            raise Refused("member_id must be a number.", 400)
        if member_id != actor["id"] and not actor["organiser"]:
            raise Refused("Only an organiser can do that for someone else.", 403)
        return member_id


# -- routes --------------------------------------------------------------
@route("GET", "/health", "anyone")
def health(request):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(request):
    accounts.request_link(request.ctx, request.body.get("email"))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", "anyone")
def login(request):
    return 200, accounts.log_in(request.ctx, request.body.get("token"))


@route("POST", "/logout")
def logout(request):
    accounts.log_out(request.ctx, request.session, everywhere=False)
    return 200, {}


@route("POST", "/logout/all")
def logout_everywhere(request):
    accounts.log_out(request.ctx, request.session, everywhere=True)
    return 200, {}


@route("GET", "/members", "organiser")
def list_members(request):
    return 200, {"members": accounts.everyone(request.ctx)}


@route("POST", "/members", "organiser")
def add_member(request):
    return 201, {"id": accounts.add_member(request.ctx, request.body)}


@route("PATCH", "/members/{id}", "organiser")
def update_member(request, member_id):
    accounts.update_member(request.ctx, member_id, request.body)
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(request, member_id):
    accounts.remove_member(request.ctx, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(request.ctx, past)}


@route("POST", "/trips", "organiser")
def create_trip(request):
    return 201, {"id": trips.create(request.ctx, request.body)}


@route("GET", "/trips/{id}")
def show_trip(request, trip_id):
    return 200, trips.view(request.ctx, request.ctx.trip(trip_id), detail=True)


@route("PATCH", "/trips/{id}", "organiser")
def update_trip(request, trip_id):
    trips.update(request.ctx, trip_id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(request, trip_id):
    trips.cancel(request.ctx, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def sign_up(request, trip_id):
    body = request.body
    if "guests" in body or isinstance(body.get("guest_name"), list):
        raise Refused("You can bring one guest only.", 400)
    given = "guest_name" in body
    guest = body.get("guest_name")
    if guest is not None:  # null means "no guest"
        guest = line(guest, "Your guest's name", required=True, limit=100)
    return 200, bookings.sign_up(request.ctx, trip_id, request.subject(), given, guest)


@route("POST", "/trips/{id}/dropout")
def drop_out(request, trip_id):
    return 200, bookings.drop_out(request.ctx, trip_id, request.subject())


@route("POST", "/trips/{id}/accept")
def accept(request, trip_id):
    return 200, bookings.accept(request.ctx, trip_id, request.subject())


@route("GET", "/log", "organiser")
def history(request):
    ctx = request.ctx
    names = {m["id"]: display_name(m) for m in ctx.db.all("SELECT * FROM members")}
    titles = {t["id"]: t["title"] for t in ctx.db.all("SELECT * FROM trips")}
    return 200, {"log": [{
        "at": clock.iso(row["at"]), "action": row["action"],
        "actor_id": row["actor_id"], "actor": names.get(row["actor_id"], "automatic"),
        "member_id": row["member_id"], "member": names.get(row["member_id"]),
        "trip_id": row["trip_id"], "trip": titles.get(row["trip_id"]),
        "detail": json.loads(row["detail"]),
    } for row in ctx.db.all("SELECT * FROM history ORDER BY id")]}


@route("GET", "/mail/failures", "organiser")
def mail_failures(request):
    rows = request.ctx.db.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
    return 200, {"failures": [{
        "to": row["address"], "subject": row["subject"], "kind": row["kind"],
        "queued_at": clock.iso(row["queued_at"]), "attempts": row["attempts"],
        "error": row["error"], "gave_up": bool(row["gave_up"]),
    } for row in rows]}  # never the body: a login link is in some of them


# -- plumbing ------------------------------------------------------------
def dispatch(app, method, target, session, body):
    """(status, reply) for one request."""
    url = urlsplit(target)
    for verb, pattern, who, function in ROUTES:
        match = pattern.fullmatch(url.path)
        if verb != method or not match:
            continue

        def work():
            ctx = app.context()
            if who != "anyone":
                ctx.actor = session and accounts.session_member(ctx, session)
                if not ctx.actor:
                    raise Refused("Please log in.", 401)
                if who == "organiser" and not ctx.actor["organiser"]:
                    raise Refused("Only an organiser can do that.", 403)
            request = Request(ctx, body, parse_qs(url.query), session)
            return function(request, *map(int, match.groups()))

        if function is health:  # answers even while other work is in hand
            return health(None)
        return app.perform(work)
    raise Refused("There is nothing here.", 404)


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= MAX_BODY:
                    raise Refused("The request is too large.", 413)
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, RecursionError):
                raise Refused("The request body must be JSON.", 400) from None
            if not isinstance(body, dict):
                raise Refused("The request body must be a JSON object.", 400)
            return body

        def _handle(self):
            try:
                scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
                session = session.strip() if scheme.lower() == "bearer" else ""
                status, reply = dispatch(app, self.command, self.path, session, self._body())
            except Refused as refusal:
                status, reply = refusal.status, {"error": str(refusal)}
            except (OverflowError, UnicodeError):  # a huge number or a broken character
                status, reply = 400, {"error": "Something in that request can't be stored."}
            except Exception:
                log.exception("%s %s failed", self.command, urlsplit(self.path).path)
                status, reply = 500, {"error": "Something went wrong. Please try again."}
            payload = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_PATCH = do_DELETE = _handle

        def log_message(self, pattern, *values):
            log.debug(pattern, *values)

    return Handler


def make_server(app, port):
    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64

    try:
        return Server(("127.0.0.1", port), make_handler(app))
    except (OSError, OverflowError) as problem:
        raise StartupError(f"Cannot listen on PORT {port}: {problem}") from None
