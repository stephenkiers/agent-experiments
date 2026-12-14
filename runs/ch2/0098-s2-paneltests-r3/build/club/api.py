"""JSON over HTTP: routes, who may call them, and replies."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, history, mail, members, places, trips
from .errors import Forbidden, Invalid, NotFound, Refused

log = logging.getLogger("club")
MAX_BODY = 64 * 1024

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
ROUTES = []


def route(method, pattern, who):
    def register(function):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,15})"))
        ROUTES.append((method, regex, who, function))
        return function
    return register


class Request:
    def __init__(self, body, query, session):
        self.body = body
        self.query = query
        self.session = session
        self.user = None

    def subject(self, ctx):
        """Whom a booking call is about: the caller, or a member_id for organisers."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user
        if not self.user["organiser"]:
            raise Forbidden("Only an organiser can do this for someone else.")
        member = ctx.member(member_id)
        if not member["active"]:
            raise Refused("That member has been removed.")
        return member


@route("GET", "/health", PUBLIC)
def health(ctx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(ctx, request):
    auth.request_link(ctx, request.body.get("email"))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", PUBLIC)
def login(ctx, request):
    return 200, auth.log_in(ctx, request.body.get("token"))


@route("POST", "/logout", MEMBER)
def logout(ctx, request):
    auth.log_out(ctx, request.session)
    return 200, {}


@route("POST", "/logout/all", MEMBER)
def logout_all(ctx, request):
    auth.log_out_everywhere(ctx, request.user["id"])
    return 200, {}


@route("GET", "/members", ORGANISER)
def member_list(ctx, request):
    return 200, {"members": members.listing(ctx)}


@route("POST", "/members", ORGANISER)
def member_add(ctx, request):
    return 201, {"id": members.add(ctx, request.user, request.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def member_update(ctx, request, member_id):
    members.update(ctx, request.user, member_id, request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def member_remove(ctx, request, member_id):
    members.remove(ctx, request.user, member_id)
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def member_erase(ctx, request, member_id):
    members.erase(ctx, request.user, member_id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def trip_list(ctx, request):
    past = request.query.get("past", [""])[0].lower() in ("true", "1", "yes")
    return 200, {"trips": trips.listing(ctx, request.user, past)}


@route("POST", "/trips", ORGANISER)
def trip_create(ctx, request):
    return 201, {"id": trips.create(ctx, request.user, request.body)}


@route("GET", "/trips/{id}", MEMBER)
def trip_show(ctx, request, trip_id):
    return 200, trips.detail(ctx, trip_id, request.user)


@route("PATCH", "/trips/{id}", ORGANISER)
def trip_update(ctx, request, trip_id):
    trips.update(ctx, request.user, trip_id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def trip_cancel(ctx, request, trip_id):
    trips.cancel(ctx, request.user, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup", MEMBER)
def trip_signup(ctx, request, trip_id):
    member = request.subject(ctx)
    return 200, bookings.sign_up(ctx, request.user, member, trip_id, request.body)


@route("POST", "/trips/{id}/dropout", MEMBER)
def trip_dropout(ctx, request, trip_id):
    """With {"guest_only": true}, removes the guest and keeps the member."""
    member = request.subject(ctx)
    if request.body.get("guest_only") is True:
        bookings.remove_guest(ctx, request.user, member, trip_id)
    else:
        bookings.drop_out(ctx, request.user, member, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/accept", MEMBER)
def trip_accept(ctx, request, trip_id):
    return 200, bookings.accept(ctx, request.user, request.subject(ctx), trip_id)


@route("GET", "/log", ORGANISER)
def log_show(ctx, request):
    return 200, {"entries": history.entries(ctx)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(ctx, request):
    return 200, {"failures": mail.failures(ctx)}


def dispatch(app, method, target, raw_body, authorisation):
    """Handles one call and returns (status, reply)."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    for route_method, regex, who, function in ROUTES:
        match = regex.fullmatch(path)
        if match and route_method == method:
            break
    else:
        raise NotFound("There is nothing at that address.")
    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        raise Invalid("The request body must be JSON.")
    if not isinstance(body, dict):
        raise Invalid("The request body must be a JSON object.")
    scheme, _, session = authorisation.partition(" ")
    request = Request(body, parse_qs(url.query),
                      session.strip() if scheme.lower() == "bearer" else "")

    if path != "/health":
        app.settle()  # so the call sees everything already due
    with app.work() as ctx:
        if who != PUBLIC:
            request.user = auth.member_for(ctx, request.session)
            if who == ORGANISER and not request.user["organiser"]:
                raise Forbidden("Only organisers can do that.")
        status, reply = function(ctx, request, *(int(g) for g in match.groups()))
    if method != "GET":
        app.mailer.flush()
    return status, reply


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _handle(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise Invalid("The request is too large.", 413)
            status, reply = dispatch(
                self.server.app, self.command, self.path, self.rfile.read(length),
                self.headers.get("Authorization", ""))
        except Refused as error:
            status, reply = error.status, {"error": str(error)}
        except ValueError:
            status, reply = 400, {"error": "The request could not be understood."}
            log.exception("Bad request")
        except Exception:
            log.exception("Request failed: %s", self.command)
            status, reply = 500, {"error": "Something went wrong. It has been logged."}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def log_message(self, *args):
        pass  # request lines are not kept; problems go to error.log


def serve(app, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.app = app
    app.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.stop()
