"""HTTP: routing, JSON and who is allowed to call what."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth, members, trips
from .errors import Refused

log = logging.getLogger(__name__)

MAX_BODY_BYTES = 64 * 1024

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
ROUTES = []


def route(method, path, access):
    pattern = re.compile(path.replace("{id}", r"(\d{1,15})"))

    def register(function):
        ROUTES.append((method, pattern, access, function))
        return function

    return register


class Request:
    def __init__(self, conn, now, data, authorization, member):
        self.conn = conn
        self.now = now
        self.data = data
        self.authorization = authorization
        self.member = member  # None on public routes


# Each handler returns (status, reply).

@route("GET", "/health", PUBLIC)
def health(request):
    return 200, {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(request):
    auth.request_link(request.conn, request.now, request.data)
    return 200, {}


@route("POST", "/login", PUBLIC)
def login(request):
    return 200, auth.log_in(request.conn, request.now, request.data)


@route("POST", "/logout", MEMBER)
def logout(request):
    auth.log_out(request.conn, request.authorization)
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(request):
    return 200, {"members": members.list_all(request.conn)}


@route("POST", "/members", ORGANISER)
def add_member(request):
    return 201, {"id": members.add(request.conn, request.data)}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(request, member_id):
    members.remove(request.conn, request.now, member_id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(request):
    return 200, {"trips": trips.list_all(request.conn, request.member)}


@route("POST", "/trips", ORGANISER)
def create_trip(request):
    return 201, {"id": trips.create(request.conn, request.now, request.data)}


@route("GET", "/trips/{id}", MEMBER)
def get_trip(request, trip_id):
    return 200, trips.get(request.conn, request.member, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(request, trip_id):
    trips.update(request.conn, request.now, trip_id, request.data)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(request, trip_id):
    trips.cancel(request.conn, request.now, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(request, trip_id):
    return 200, trips.sign_up(request.conn, request.now, request.member, trip_id)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(request, trip_id):
    trips.drop_out(request.conn, request.now, request.member, trip_id)
    return 200, {}


def _match(method, path):
    path_exists = False
    for route_method, pattern, access, function in ROUTES:
        found = pattern.fullmatch(path)
        if found:
            path_exists = True
            if route_method == method:
                return access, function, [int(part) for part in found.groups()]
    if path_exists:
        raise Refused(405, "method not allowed")
    raise Refused(404, "not found")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # do not let a stalled client hold a thread for ever

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "something went wrong"}
        else:
            self.server.deliver_mail()  # before replying, so it is already sent
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _dispatch(self):
        # Read the body first, so a refusal does not leave it unread.
        body = self._read_body()
        access, function, ids = _match(self.command, self.path.partition("?")[0])
        authorization = self.headers.get("Authorization")
        with self.server.db.transaction() as conn:
            now = self.server.clock.now()
            member = None
            if access != PUBLIC:
                member = auth.member_for_header(conn, now, authorization)
                if access == ORGANISER and not member["organiser"]:
                    raise Refused(403, "only organisers can do that")
            data = self._parse(body)
            return function(Request(conn, now, data, authorization, member), *ids)

    def _read_body(self):
        length = self.headers.get("Content-Length", "0")
        if not (length.isascii() and length.isdigit()):
            raise Refused(400, "bad Content-Length")
        if int(length) > MAX_BODY_BYTES:
            raise Refused(413, "request body is too large")
        return self.rfile.read(int(length))

    @staticmethod
    def _parse(body):
        if not body.strip():
            return {}
        try:
            data = json.loads(body)
        except (ValueError, RecursionError):
            raise Refused(400, "the body is not valid JSON") from None
        if not isinstance(data, dict):
            raise Refused(400, "the body must be a JSON object")
        return data

    def _reply(self, status, reply):
        payload = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library itself are JSON too."""
        self._reply(code, {"error": message or "bad request"})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, db, clock, deliver_mail):
        super().__init__(address, Handler)
        self.db = db
        self.clock = clock
        self.deliver_mail = deliver_mail
