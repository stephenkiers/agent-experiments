"""The JSON-over-HTTP interface."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import history, mail, members, signups, trips
from .errors import Refused

MAX_BODY = 64 * 1024
log = logging.getLogger(__name__)

# Who may call a route.
PUBLIC, MEMBER, ORGANISER = range(3)
ROUTES = []


def route(method, pattern, who):
    def register(function):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,15})")), who, function))
        return function
    return register


class Request:
    def __init__(self, body, query, session):
        self.body = body
        self.query = query
        self.session = session
        self.user = None

    def subject(self, ctx):
        """Whose booking: the caller's, or for an organiser anyone named in member_id."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user
        if not self.user["organiser"]:
            raise Refused("Only an organiser can act for someone else.", 403)
        return members.active_member(ctx, member_id)


# Each handler returns (status, reply).

@route("GET", "/health", PUBLIC)
def health(ctx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(ctx, request):
    members.request_link(ctx, request.body)
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", PUBLIC)
def login(ctx, request):
    return 200, members.log_in(ctx, request.body)


@route("POST", "/logout", MEMBER)
def logout(ctx, request):
    members.log_out(ctx, request.session)
    return 200, {}


@route("POST", "/logout/all", MEMBER)
def logout_all(ctx, request):
    members.sign_out_everywhere(ctx, request.user["id"])
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(ctx, request):
    return 200, {"members": members.listing(ctx)}


@route("POST", "/members", ORGANISER)
def add_member(ctx, request):
    return 201, {"id": members.add(ctx, request.user, request.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def edit_member(ctx, request, member_id):
    members.edit(ctx, request.user, member_id, request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(ctx, request, member_id):
    members.remove(ctx, request.user, member_id)
    return 200, {}


@route("POST", "/members/{id}/signout", ORGANISER)
def sign_member_out(ctx, request, member_id):
    members.active_member(ctx, member_id)
    members.sign_out_everywhere(ctx, member_id)
    ctx.log(request.user, "signed_out", member_id=member_id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(ctx, request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(ctx, request.user, past)}


@route("POST", "/trips", ORGANISER)
def create_trip(ctx, request):
    return 201, {"id": trips.create(ctx, request.user, request.body)}


@route("GET", "/trips/{id}", MEMBER)
def get_trip(ctx, request, trip_id):
    return 200, trips.get(ctx, request.user, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(ctx, request, trip_id):
    trips.update(ctx, request.user, trip_id, request.body)
    return 200, trips.get(ctx, request.user, trip_id)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(ctx, request, trip_id):
    trips.cancel(ctx, request.user, trip_id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/signup", MEMBER)
def signup(ctx, request, trip_id):
    return 200, signups.signup(ctx, request.user, request.subject(ctx), trip_id, request.body)


@route("POST", "/trips/{id}/dropout", MEMBER)
def dropout(ctx, request, trip_id):
    signups.dropout(ctx, request.user, request.subject(ctx), trip_id)
    return 200, {}


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(ctx, request, trip_id):
    return 200, signups.accept(ctx, request.user, request.subject(ctx), trip_id)


@route("GET", "/log", ORGANISER)
def read_log(ctx, request):
    return 200, {"log": history.listing(ctx)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(ctx, request):
    return 200, {"failures": mail.failures(ctx)}


def dispatch(app, method, target, headers, raw_body):
    url = urlsplit(target)
    path_known = False
    for route_method, pattern, who, function in ROUTES:
        match = pattern.fullmatch(url.path)
        if not match:
            continue
        path_known = True
        if route_method == method:
            break
    else:
        if path_known:
            raise Refused("That method is not allowed here.", 405)
        raise Refused("Not found.", 404)

    if function is health:
        return health(None, None)
    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        raise Refused("The request body is not valid JSON.", 400)
    if not isinstance(body, dict):
        raise Refused("The request body must be a JSON object.", 400)
    scheme, _, session = headers.get("Authorization", "").partition(" ")
    session = session.strip() if scheme.lower() == "bearer" else ""
    request = Request(body, parse_qs(url.query), session)

    def operation(ctx):
        if who != PUBLIC:
            request.user = members.session_member(ctx, request.session)
            if who == ORGANISER and not request.user["organiser"]:
                raise Refused("Only an organiser can do that.", 403)
        return function(ctx, request, *map(int, match.groups()))

    return app.perform(operation)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _handle(self):
        try:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise Refused("Bad Content-Length.", 400)
            if not 0 <= length <= MAX_BODY:
                raise Refused("The request body is too large.", 413)
            raw = self.rfile.read(length)
            status, reply = dispatch(self.server.app, self.command, self.path, self.headers, raw)
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
        except Exception:
            log.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong on the server."}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)
