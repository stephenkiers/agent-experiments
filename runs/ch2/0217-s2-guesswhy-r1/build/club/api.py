"""The HTTP side: routes, JSON in and out, errors. The rules themselves live elsewhere."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import auth, mail, members, scheduler, trips
from .errors import ApiError, bad_request, not_found
from .model import get_trip, record, require_member

log = logging.getLogger("club.api")
MAX_BODY = 1_000_000


class Request:
    def __init__(self, ctx, method, params, query, body, member, header):
        self.ctx, self.method, self.params = ctx, method, params
        self.query, self.body, self.member, self.header = query, body, member, header

    def trip_id(self):
        return int(self.params["trip_id"])


# ---- handlers: each returns (status, json body) -----------------------------------------

def health(req):
    return 200, {"status": "ok"}


def login_request(req):
    return 200, auth.request_login(req.ctx, req.body)


def login(req):
    return 200, auth.login(req.ctx, req.body)


def logout(req):
    auth.logout(req.ctx, req.header)
    return 200, {"ok": True}


def whoami(req):
    return 200, members.serialise(req.member)


def list_members(req):
    found = sorted(req.ctx.state["members"].values(), key=lambda m: m["id"])
    return 200, {"members": [members.serialise(m) for m in found]}


def add_member(req):
    member = members.add_member(req.ctx, req.member, req.body)
    return 201, {"id": member["id"]}


def update_member(req):
    member = members.update_member(req.ctx, req.member, int(req.params["member_id"]), req.body)
    return 200, members.serialise(member)


def remove_member(req):
    members.remove_member(req.ctx, req.member, int(req.params["member_id"]))
    return 200, {"ok": True}


def create_trip(req):
    trip = trips.create_trip(req.ctx, req.member, req.body)
    return 201, {"id": trip["id"]}


def update_trip(req):
    trip = trips.update_trip(req.ctx, req.member, req.trip_id(), req.body)
    return 200, trips.view(req.ctx, trip, req.member, detail=True)


def cancel_trip(req):
    trip = trips.cancel_trip(req.ctx, req.member, req.trip_id(), req.body)
    return 200, trips.view(req.ctx, trip, req.member, detail=True)


def list_trips(req):
    include_past = req.query.get("include_past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.list_trips(req.ctx, req.member, include_past)}


def show_trip(req):
    trip = get_trip(req.ctx, req.trip_id())
    return 200, trips.view(req.ctx, trip, req.member, detail=True)


def signup(req):
    return 200, trips.signup(req.ctx, req.member, req.trip_id(), req.body)


def dropout(req):
    trips.dropout(req.ctx, req.member, req.trip_id(), req.body)
    return 200, {"ok": True}


def accept(req):
    return 200, trips.accept(req.ctx, req.member, req.trip_id(), req.body)


def show_log(req):
    entries = req.ctx.state["log"]
    for field in ("trip_id", "member_id"):
        if field in req.query:
            try:
                wanted = int(req.query[field][0])
            except ValueError:
                raise bad_request(f"{field} must be a number.")
            entries = [e for e in entries if e[field] == wanted]
    return 200, {"log": list(reversed(entries))}  # newest first


def mail_failures(req):
    return 200, {"failures": mail.failures(req.ctx)}


# (method, path pattern, who may call: public | member | organiser, handler)
ROUTES = [
    ("GET", r"/health", "public", health),
    ("POST", r"/login/request", "public", login_request),
    ("POST", r"/login", "public", login),
    ("POST", r"/logout", "member", logout),
    ("GET", r"/me", "member", whoami),
    ("GET", r"/members", "organiser", list_members),
    ("POST", r"/members", "organiser", add_member),
    ("PATCH", r"/members/(?P<member_id>\d+)", "organiser", update_member),
    ("DELETE", r"/members/(?P<member_id>\d+)", "organiser", remove_member),
    ("GET", r"/trips", "member", list_trips),
    ("POST", r"/trips", "organiser", create_trip),
    ("GET", r"/trips/(?P<trip_id>\d+)", "member", show_trip),
    ("PATCH", r"/trips/(?P<trip_id>\d+)", "organiser", update_trip),
    ("POST", r"/trips/(?P<trip_id>\d+)/cancel", "organiser", cancel_trip),
    ("POST", r"/trips/(?P<trip_id>\d+)/signup", "member", signup),
    ("POST", r"/trips/(?P<trip_id>\d+)/dropout", "member", dropout),
    ("POST", r"/trips/(?P<trip_id>\d+)/accept", "member", accept),
    ("GET", r"/log", "organiser", show_log),
    ("GET", r"/mail/failures", "organiser", mail_failures),
]
ROUTES = [(m, re.compile(p + "$"), who, h) for m, p, who, h in ROUTES]


def dispatch(ctx, method, raw_path, header, raw_body):
    """Run one call. Returns (status, body). Never raises."""
    url = urlparse(raw_path)
    path = url.path.rstrip("/") or "/"
    with ctx.lock:
        try:
            handler, who, params = _find_route(method, path)
            body = _parse_body(raw_body) if method in ("POST", "PATCH", "PUT") else {}
            member = None
            if who != "public":
                member = auth.authenticate(ctx, header)
                if who == "organiser":
                    auth.require_organiser(member)
            status, reply = handler(Request(ctx, method, params, parse_qs(url.query), body,
                                            member, header))
            ctx.store.commit()
        except ApiError as exc:
            ctx.store.rollback()
            return exc.status, {"error": exc.message}
        except Exception:
            log.exception("unexpected error on %s %s", method, raw_path)
            ctx.store.rollback()
            return 500, {"error": "Something went wrong on our side. The organisers can "
                                  "find details in the server log."}
    if method != "GET":
        scheduler.tick(ctx)  # reminders and mail for what just changed, without waiting
    return status, reply


def _find_route(method, path):
    path_known = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.match(path)
        if match:
            path_known = True
            if route_method == method:
                return handler, who, match.groupdict()
    if path_known:
        raise ApiError(405, "That method is not allowed here.")
    raise not_found("There is nothing at that address.")


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError:
        raise bad_request("The request body must be valid JSON.")
    if not isinstance(body, dict):
        raise bad_request("The request body must be a JSON object.")
    return body


def make_server(ctx, port):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _serve(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                status, reply = 413, {"error": "That request is too large."}
                self.rfile.read(length)
            else:
                raw = self.rfile.read(length).decode("utf-8", errors="replace") if length else ""
                status, reply = dispatch(ctx, self.command, self.path,
                                         self.headers.get("Authorization"), raw)
            payload = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _serve

        def log_message(self, fmt, *args):
            log.debug("%s %s", self.address_string(), fmt % args)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server
