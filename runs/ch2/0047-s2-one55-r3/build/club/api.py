"""HTTP and JSON: which URL does what, and who may call it."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import members, trips, views
from .errors import Refused

MAX_BODY = 64 * 1024
PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
log = logging.getLogger("club")

ROUTES = []


def route(method, pattern, who=MEMBER):
    """Register a handler. It is called with (tx, request) and returns (status, reply)."""
    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,18})") + "$")
        ROUTES.append((method, regex, who, handler))
        return handler
    return register


class Request:
    def __init__(self, body, query, item_id):
        self.body = body
        self.query = query
        self.id = item_id
        self.user = None

    def subject(self, tx):
        """The member being signed up or dropped out: yourself, or `member_id` for organisers."""
        member_id = self.body.get("member_id", self.user["id"])
        if member_id != self.user["id"] and not self.user["organiser"]:
            raise Refused(403, "Only an organiser can do this for someone else.")
        return members.get_active(tx, member_id)


@route("GET", "/health", PUBLIC)
def health(tx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(tx, request):
    members.request_login(tx, request.body)
    return 200, {}


@route("POST", "/login", PUBLIC)
def login(tx, request):
    return 200, members.log_in(tx, request.body)


@route("GET", "/members", ORGANISER)
def list_members(tx, request):
    active = [views.member_record(m) for m in tx.state["members"].values() if m["active"]]
    return 200, {"members": sorted(active, key=lambda m: m["name"].lower())}


@route("POST", "/members", ORGANISER)
def add_member(tx, request):
    return 201, {"id": members.add(tx, request.body)}


@route("PATCH", "/members/{id}")
def update_member(tx, request):
    members.update(tx, request.id, request.user, request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(tx, request):
    members.remove(tx, request.id)
    return 200, {}


@route("GET", "/trips")
def list_trips(tx, request):
    include_past = request.query.get("past") == ["true"]
    return 200, {"trips": views.trip_list(tx, request.user, include_past)}


@route("POST", "/trips", ORGANISER)
def create_trip(tx, request):
    return 201, {"id": trips.create(tx, request.user, request.body)}


@route("GET", "/trips/{id}")
def show_trip(tx, request):
    return 200, views.detail(tx, trips.get_trip(tx, request.id), request.user)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(tx, request):
    trips.update(tx, request.id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(tx, request):
    trips.cancel(tx, request.id)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def sign_up(tx, request):
    return 200, trips.sign_up(tx, request.id, request.subject(tx), request.user, request.body)


@route("POST", "/trips/{id}/dropout")
def drop_out(tx, request):
    trips.drop_out(tx, request.id, request.subject(tx), request.user, request.body)
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(tx, request):
    return 200, trips.accept(tx, request.id, request.subject(tx), request.user)


def dispatch(app, method, target, headers, body):
    url = urlsplit(target)
    path_known = False
    for route_method, regex, who, handler in ROUTES:
        match = regex.match(url.path)
        if not match:
            continue
        path_known = True
        if route_method != method:
            continue
        item_id = int(match.group(1)) if match.groups() else None
        request = Request(body, parse_qs(url.query), item_id)
        if handler is health:
            return handler(None, request)
        # GETs never change anything, so they need no copy of the state and no save.
        with (app.read() if method == "GET" else app.transaction()) as tx:
            if who != PUBLIC:
                scheme, _, session = headers.get("Authorization", "").partition(" ")
                request.user = members.for_session(tx, session.strip() if scheme == "Bearer" else "")
                if who == ORGANISER and not request.user["organiser"]:
                    raise Refused(403, "Only an organiser can do that.")
            return handler(tx, request)
    if path_known:
        raise Refused(405, "That method is not allowed here.")
    raise Refused(404, "Not found.")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds a silent client may hold a connection

    def handle_request(self):
        try:
            status, reply = dispatch(self.server.app, self.command, self.path, self.headers,
                                     self.read_body())
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong."}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = handle_request

    def read_body(self):
        length = self.headers.get("Content-Length", "0")
        if not length.isdigit() or int(length) > MAX_BODY:
            raise Refused(413, "The request body is too large or its length is wrong.")
        raw = self.rfile.read(int(length))
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The body must be a JSON object.")
        return body

    def log_message(self, format, *args):
        pass  # request lines are not worth keeping, and URLs may one day carry secrets


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def make_server(app, port):
    server = Server(("127.0.0.1", port), Handler)
    server.app = app
    return server
