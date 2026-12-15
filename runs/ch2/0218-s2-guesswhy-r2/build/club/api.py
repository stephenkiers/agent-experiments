"""HTTP layer: routing, JSON in and out, authentication, and the worker thread."""
import json
import re
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import members, trips
from .errors import ApiError, bad_request, not_found

MAX_BODY = 1024 * 1024
ROUTES = []  # (method, compiled path, function, access) where access is None|"member"|"organiser"


def route(method, pattern, access="member"):
    def register(function):
        ROUTES.append((method, re.compile("^" + pattern + "$"), function, access))
        return function
    return register


class Request:
    def __init__(self, ctx, member, body, query, params, auth_header):
        self.ctx, self.member, self.body = ctx, member, body
        self.query, self.params, self.auth_header = query, params, auth_header

    def trip(self):
        return trips.get_trip(self.ctx, int(self.params["id"]))


# -- endpoints -------------------------------------------------------------------------------

@route("GET", "/health", access=None)
def health(req):
    return 200, {"status": "ok"}


@route("POST", "/login/request", access=None)
def login_request(req):
    members.request_login(req.ctx, req.body)
    return 200, {"status": "ok"}  # the same whether or not the address is a member


@route("POST", "/login", access=None)
def login(req):
    return 200, members.login(req.ctx, req.body)


@route("POST", "/logout")
def logout(req):
    members.logout(req.ctx, req.auth_header)
    return 200, {"status": "ok"}


@route("POST", "/members", access="organiser")
def add_member(req):
    member = members.add_member(req.ctx, req.member, req.body)
    return 201, {"id": member["id"]}


@route("GET", "/members", access="organiser")
def list_members(req):
    everyone = sorted(req.ctx.store.data["members"].values(), key=lambda m: m["id"])
    return 200, {"members": [members.public_member(m) for m in everyone]}


@route("DELETE", r"/members/(?P<id>\d+)", access="organiser")
def remove_member(req):
    member = req.ctx.member(int(req.params["id"]))
    if member is None:
        raise not_found("No such member.")
    members.remove_member(req.ctx, req.member, member)
    return 200, {"id": member["id"], "active": False}


@route("POST", "/trips", access="organiser")
def create_trip(req):
    return 201, {"id": trips.create_trip(req.ctx, req.member, req.body)["id"]}


@route("GET", "/trips")
def list_trips(req):
    past = req.query.get("past", ["false"])[0].lower() in ("true", "1", "yes")
    return 200, {"trips": trips.list_trips(req.ctx, req.member, past)}


@route("GET", r"/trips/(?P<id>\d+)")
def get_trip(req):
    return 200, trips.trip_view(req.ctx, req.trip(), req.member, detail=True)


@route("PATCH", r"/trips/(?P<id>\d+)", access="organiser")
def update_trip(req):
    trip = req.trip()
    trips.update_trip(req.ctx, req.member, trip, req.body)
    return 200, trips.trip_view(req.ctx, trip, req.member, detail=True)


@route("POST", r"/trips/(?P<id>\d+)/cancel", access="organiser")
def cancel_trip(req):
    trip = req.trip()
    trips.cancel_trip(req.ctx, req.member, trip)
    return 200, trips.trip_view(req.ctx, trip, req.member, detail=True)


def _status_reply(req, trip, target):
    return 200, trips.my_state(req.ctx, trip, target["id"])


@route("POST", r"/trips/(?P<id>\d+)/signup")
def sign_up(req):
    allowed = {"guest_name", "member_id"}
    unknown = sorted(set(req.body) - allowed)
    if unknown:
        raise bad_request("Unknown field: %s." % ", ".join(unknown))
    trip, target = req.trip(), members.target_member(req.ctx, req.member, req.body)
    trips.sign_up(req.ctx, req.member, trip, target, req.body)
    return _status_reply(req, trip, target)


@route("POST", r"/trips/(?P<id>\d+)/dropout")
def drop_out(req):
    unknown = sorted(set(req.body) - {"guest", "member_id"})
    if unknown:
        raise bad_request("Unknown field: %s." % ", ".join(unknown))
    trip, target = req.trip(), members.target_member(req.ctx, req.member, req.body)
    trips.drop_out(req.ctx, req.member, trip, target, req.body.get("guest") is True)
    return _status_reply(req, trip, target)


@route("POST", r"/trips/(?P<id>\d+)/accept")
def accept(req):
    trip, target = req.trip(), members.target_member(req.ctx, req.member, req.body)
    trips.accept(req.ctx, req.member, trip, target)
    return _status_reply(req, trip, target)


@route("GET", "/log", access="organiser")
def read_log(req):
    entries = list(reversed(req.ctx.store.data["log"]))
    return 200, {"log": entries}


@route("GET", "/mail/failures", access="organiser")
def mail_failures(req):
    return 200, {"failures": req.ctx.mailer.failures()}


# -- plumbing --------------------------------------------------------------------------------

def dispatch(ctx, method, target, body_reader, auth_header):
    """Turn one request into (status, JSON-able). Raises ApiError for refusals."""
    parts = urlsplit(target)
    path_matched = False
    body = body_reader() if method != "GET" else {}  # read before taking the lock
    for route_method, pattern, function, access in ROUTES:
        match = pattern.match(parts.path.rstrip("/") or "/")
        if not match:
            continue
        path_matched = True
        if route_method != method:
            continue
        with ctx.store.lock:
            member = None
            if access is not None:
                member = members.authenticate(ctx, auth_header)
                if access == "organiser":
                    members.require_organiser(member)
            req = Request(ctx, member, body, parse_qs(parts.query), match.groupdict(),
                          auth_header)
            if method == "GET":
                return function(req)
            with ctx.store.transaction():
                return function(req)
    if path_matched:
        raise ApiError(405, "That method is not allowed here.")
    raise not_found("No such page.")


def make_handler(ctx):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # request logging is off; errors are logged by us
            pass

        def _read_body(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                self.close_connection = True
                raise ApiError(413, "The request is too large.")
            raw = self.rfile.read(length) if length else b""
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw)
            except ValueError:
                raise bad_request("The request body is not valid JSON.")
            if not isinstance(body, dict):
                raise bad_request("The request body must be a JSON object.")
            return body

        def _handle(self):
            try:
                status, payload = dispatch(ctx, self.command, self.path, self._read_body,
                                           self.headers.get("Authorization"))
            except ApiError as error:
                status, payload = error.status, {"error": error.message}
            except Exception:
                ctx.log("unexpected error on %s %s\n%s" % (
                    self.command, self.path, traceback.format_exc()))
                status, payload = 500, {"error": "Something went wrong on our side."}
            else:
                try:
                    ctx.tick()  # reminders and mail caused by this request go out at once
                except Exception:
                    ctx.log("tick failed\n" + traceback.format_exc())
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _handle

    return Handler


def start_worker(ctx, interval=0.5):
    """Background thread: timed work happens without anyone making a request."""
    def loop():
        while True:
            try:
                ctx.tick()
            except Exception:
                ctx.log("worker error\n" + traceback.format_exc())
            threading.Event().wait(interval)

    threading.Thread(target=loop, daemon=True, name="worker").start()


def serve(ctx, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(ctx))
    server.daemon_threads = True
    start_worker(ctx)
    ctx.log("listening on 127.0.0.1:%d" % port)
    server.serve_forever()
