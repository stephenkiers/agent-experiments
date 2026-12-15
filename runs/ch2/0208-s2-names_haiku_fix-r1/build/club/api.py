"""The HTTP interface: routes, request parsing, and JSON replies.

Each request runs inside one store transaction. A refused request raises
ApiError, which rolls the transaction back and sends its status and message.
"""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, history, members, trips
from .errors import ApiError
from .mail import failures_view
from .people import require_member

log = logging.getLogger("club")
MAX_BODY_BYTES = 1_000_000

ROUTES = []


class Route:
    def __init__(self, method, pattern, access, handler):
        self.method = method
        self.pattern = re.compile(f"^{pattern}$")
        self.access = access  # "none", "member" or "organiser"
        self.handler = handler


def route(method, pattern, access="member"):
    def register(handler):
        ROUTES.append(Route(method, pattern, access, handler))
        return handler

    return register


class Request:
    """What a handler gets: the context, the open state, the body, and who is calling."""

    def __init__(self, ctx, state, body, query, params, actor, token):
        self.ctx = ctx
        self.state = state
        self.body = body
        self.query = query
        self.params = params
        self.actor = actor
        self.token = token  # the session token the caller presented, if any

    def int_param(self, index=0):
        return int(self.params[index])


# ---------------------------------------------------------------- handlers

@route("GET", r"/health", access="none")
def health(req):
    return 200, {"status": "ok"}


@route("POST", r"/login/request", access="none")
def login_request(req):
    auth.request_link(req.ctx, req.state, req.body.get("email"))
    return 200, {}


@route("POST", r"/login", access="none")
def login(req):
    return 200, auth.exchange_link(req.ctx, req.state, req.body.get("token"))


@route("POST", r"/logout")
def logout(req):
    auth.end_session(req.state, req.token)
    return 200, {}


@route("POST", r"/logout/all")
def logout_all(req):
    auth.end_all_sessions(req.state, req.actor["id"])
    return 200, {}


@route("POST", r"/members", access="organiser")
def add_member(req):
    member_id = members.add_member(req.ctx, req.state, req.actor, req.body)
    return 201, {"id": member_id}


@route("GET", r"/members", access="organiser")
def list_members(req):
    return 200, {"members": members.list_members(req.state)}


@route("PATCH", r"/members/(\d+)", access="organiser")
def update_member(req):
    member_id = req.int_param()
    view = members.update_member(req.ctx, req.state, req.actor, member_id, req.body)
    return 200, view


@route("DELETE", r"/members/(\d+)", access="organiser")
def remove_member(req):
    member = _member(req)
    members.remove_member(req.ctx, req.state, req.actor, member)
    return 200, {}


@route("POST", r"/members/(\d+)/erase", access="organiser")
def erase_member(req):
    member = _member(req)
    members.erase_member(req.ctx, req.state, req.actor, member)
    return 200, {}


@route("GET", r"/log", access="organiser")
def read_log(req):
    return 200, {"log": history.read_log(req.state)}


@route("GET", r"/mail/failures", access="organiser")
def mail_failures(req):
    return 200, {"failures": failures_view(req.state)}


@route("GET", r"/trips")
def list_trips(req):
    include_past = req.query.get("past", "").lower() in ("true", "1", "yes")
    listed = trips.list_trips(req.ctx, req.state, req.actor, include_past)
    return 200, {"trips": listed}


@route("POST", r"/trips", access="organiser")
def create_trip(req):
    trip = trips.create_trip(req.ctx, req.state, req.actor, req.body)
    return 201, {"id": trip["id"]}


@route("GET", r"/trips/(\d+)")
def get_trip(req):
    trip = _trip(req)
    return 200, trips.get_trip(req.ctx, req.state, req.actor, trip)


@route("PATCH", r"/trips/(\d+)", access="organiser")
def update_trip(req):
    trip = _trip(req)
    return 200, trips.update_trip(req.ctx, req.state, req.actor, trip, req.body)


@route("POST", r"/trips/(\d+)/cancel", access="organiser")
def cancel_trip(req):
    trip = _trip(req)
    return 200, trips.cancel_trip(req.ctx, req.state, req.actor, trip, req.body)


@route("POST", r"/trips/(\d+)/signup")
def signup(req):
    trip = _trip(req)
    return 200, trips.signup(req.ctx, req.state, req.actor, trip, req.body)


@route("POST", r"/trips/(\d+)/dropout")
def dropout(req):
    trip = _trip(req)
    return 200, trips.dropout(req.ctx, req.state, req.actor, trip, req.body)


@route("POST", r"/trips/(\d+)/accept")
def accept(req):
    trip = _trip(req)
    return 200, trips.accept(req.ctx, req.state, req.actor, trip)


@route("DELETE", r"/trips/(\d+)/guest")
def remove_guest(req):
    trip = _trip(req)
    return 200, trips.remove_guest(req.ctx, req.state, req.actor, trip, req.body)


def _member(req):
    return require_member(req.state, req.int_param())


def _trip(req):
    return trips.require_trip(req.state, req.int_param())


# ---------------------------------------------------------------- dispatch

def parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError:
        raise ApiError(400, "The request body isn't valid JSON.") from None
    if not isinstance(body, dict):
        raise ApiError(400, "The request body should be a JSON object, such as {}.")
    return body


def dispatch(app, method, target, authorization, raw_body):
    """Handle one request. Returns (status, reply dict)."""
    parts = urlsplit(target)
    path = parts.path.rstrip("/") or "/"
    query = {key: values[-1] for key, values in parse_qs(parts.query).items()}

    matched, path_known = None, False
    for candidate in ROUTES:
        found = candidate.pattern.match(path)
        if not found:
            continue
        path_known = True
        if candidate.method == method:
            matched = (candidate, found.groups())
            break
    if matched is None:
        if path_known:
            return 405, {"message": "That action isn't allowed on this address."}
        return 404, {"message": "There's no such address on this service."}
    chosen, params = matched

    try:
        body = parse_body(raw_body)
        ctx = app.context()
        with app.store.transaction() as state:
            actor, token = None, None
            if chosen.access != "none":
                actor, token = auth.current_member(ctx, state, authorization)
                if chosen.access == "organiser" and not actor["organiser"]:
                    raise ApiError(403, "Only organisers can do that.")
            req = Request(ctx, state, body, query, params, actor, token)
            status, reply = chosen.handler(req)
        app.mailer.deliver(app.store, app.clock)
        return status, reply
    except ApiError as exc:
        return exc.status, {"message": exc.message}
    except Exception:
        log.exception("Unhandled error handling %s %s", method, path)
        return 500, {"message": "Something went wrong on our side. It has been logged; please try again."}


class Handler(BaseHTTPRequestHandler):
    server_version = "ClubTrips"
    sys_version = ""

    def _handle(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(400, {"message": "The Content-Length header isn't a number."})
        if length > MAX_BODY_BYTES:
            return self._send(413, {"message": "The request is too large."})
        raw = self.rfile.read(length).decode("utf-8", errors="replace") if length else ""
        status, reply = dispatch(
            self.server.app, self.command, self.path, self.headers.get("Authorization"), raw
        )
        self._send(status, reply)

    def _send(self, status, reply):
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = _handle

    def log_message(self, format, *args):
        pass  # requests aren't logged; failures are (see errors.log)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, app):
        super().__init__(address, Handler)
        self.app = app


def make_server(app, port):
    """A server on 127.0.0.1. Pass port 0 to pick any free port."""
    return Server(("127.0.0.1", port), app)
