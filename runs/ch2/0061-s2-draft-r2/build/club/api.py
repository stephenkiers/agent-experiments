"""HTTP: routing, who may call what, and JSON in and out."""
import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, trips
from .errors import Refused

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"


class Request:
    def __init__(self, ctx, body, query, ids, caller):
        self.ctx, self.body, self.query, self.ids, self.caller = ctx, body, query, ids, caller

    def subject(self):
        """The member being acted for: the caller, or `member_id` if an organiser."""
        member_id = self.body.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == self.caller["id"]):
            return self.caller, False
        if not self.caller["organiser"]:
            raise Refused(403, "Only an organiser can do that for someone else.")
        return members.get(self.ctx, member_id), True


def health(r):
    return 200, {"status": "ok"}


def login_request(r):
    members.request_link(r.ctx, r.body)
    return 200, {}


def login(r):
    return 200, members.log_in(r.ctx, r.body)


def list_members(r):
    return 200, {"members": members.listing(r.ctx)}


def add_member(r):
    return 201, {"id": members.add(r.ctx, r.body)}


def remove_member(r):
    members.remove(r.ctx, r.ids[0])
    return 200, {}


def list_trips(r):
    past = r.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(r.ctx, r.caller, past)}


def create_trip(r):
    return 201, {"id": trips.create(r.ctx, r.caller, r.body)}


def show_trip(r):
    trip = trips.Trip(r.ctx, r.ids[0])
    return 200, trips.view(r.ctx, trip, r.caller, detail=True)


def change_trip(r):
    trips.change(r.ctx, r.ids[0], r.body)
    return 200, {}


def cancel_trip(r):
    trips.cancel(r.ctx, r.ids[0])
    return 200, {}


def sign_up(r):
    member, by_organiser = r.subject()
    return 200, bookings.sign_up(
        r.ctx, r.ids[0], member, r.body.get("guest_name"), by_organiser)


def drop_out(r):
    member, by_organiser = r.subject()
    return 200, bookings.drop_out(r.ctx, r.ids[0], member, by_organiser)


def accept(r):
    member, by_organiser = r.subject()
    return 200, bookings.accept(r.ctx, r.ids[0], member, by_organiser)


ROUTES = [
    ("GET", r"/health", ANYONE, health),
    ("POST", r"/login/request", ANYONE, login_request),
    ("POST", r"/login", ANYONE, login),
    ("GET", r"/members", ORGANISER, list_members),
    ("POST", r"/members", ORGANISER, add_member),
    ("DELETE", r"/members/(\d{1,18})", ORGANISER, remove_member),
    ("GET", r"/trips", MEMBER, list_trips),
    ("POST", r"/trips", ORGANISER, create_trip),
    ("GET", r"/trips/(\d{1,18})", MEMBER, show_trip),
    ("PATCH", r"/trips/(\d{1,18})", ORGANISER, change_trip),
    ("POST", r"/trips/(\d{1,18})/cancel", ORGANISER, cancel_trip),
    ("POST", r"/trips/(\d{1,18})/signup", MEMBER, sign_up),
    ("POST", r"/trips/(\d{1,18})/dropout", MEMBER, drop_out),
    ("POST", r"/trips/(\d{1,18})/accept", MEMBER, accept),
]


def _find_route(method, path):
    path_exists = False
    for route_method, pattern, access, handler in ROUTES:
        match = re.fullmatch(pattern, path)
        if match:
            path_exists = True
            if route_method == method:
                return access, handler, [int(group) for group in match.groups()]
    if path_exists:
        raise Refused(405, "That can't be done here.")
    raise Refused(404, "Not found.")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _handle(self):
        try:
            raw = self._read_body()
            url = urlsplit(self.path)
            access, handler, ids = _find_route(self.command, url.path)
            if handler is health:  # must not wait on the database
                return self._reply(*health(None))
            body = self._parse(raw)
            with self.server.store.transaction() as ctx:
                caller = None
                if access != ANYONE:
                    scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                    caller = members.from_session(
                        ctx, session.strip() if scheme.lower() == "bearer" else "")
                    if access == ORGANISER and not caller["organiser"]:
                        raise Refused(403, "Only organisers can do that.")
                status, result = handler(Request(ctx, body, parse_qs(url.query), ids, caller))
            # Reply only after the change is saved and its emails are written.
            self._reply(status, result)
        except Refused as refusal:
            self._reply(refusal.status, {"error": refusal.message})
        except Exception:
            traceback.print_exc()
            self._reply(500, {"error": "Something went wrong."})

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length.") from None
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "That request is too big.")
        return self.rfile.read(length)

    def _parse(self, raw):
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The request body isn't valid JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The request body must be a JSON object.")
        return body

    def _reply(self, status, result):
        data = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        self._reply(code, {"error": message or "Bad request."})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, store):
        self.store = store
        super().__init__(address, Handler)


def make_server(port, store):
    return Server(("127.0.0.1", port), store)
