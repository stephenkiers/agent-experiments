"""HTTP: routing, reading JSON, checking who is calling, and replying."""

import json
import re
import traceback
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import auth, claims, members
from .errors import Forbidden, NotFound, Refused
from .mail import Outbox

MAX_BODY = 64 * 1024

# Who may call a route.
ANYONE, MEMBER, TREASURER = "anyone", "member", "treasurer"

ID = r"([0-9]{1,15})"
ROUTES = [
    ("GET", r"/health", ANYONE, lambda request: (200, {"status": "ok"})),
    ("POST", r"/login/request", ANYONE, auth.request_link),
    ("POST", r"/login", ANYONE, auth.log_in),
    ("POST", r"/logout", MEMBER, auth.log_out),
    ("GET", r"/members", TREASURER, members.list_all),
    ("POST", r"/members", TREASURER, members.add),
    ("DELETE", rf"/members/{ID}", TREASURER, members.remove),
    ("GET", r"/claims", MEMBER, claims.list_visible),
    ("POST", r"/claims", MEMBER, claims.submit),
    ("GET", rf"/claims/{ID}", MEMBER, claims.show),
    ("POST", rf"/claims/{ID}/approve", TREASURER, claims.approve),
    ("POST", rf"/claims/{ID}/reject", TREASURER, claims.reject),
    ("POST", rf"/claims/{ID}/paid", TREASURER, claims.mark_paid),
]


@dataclass
class Request:
    """What a route's function is given."""
    conn: object
    outbox: Outbox
    now: object
    body: dict
    session: str
    member: object = None  # set for MEMBER and TREASURER routes


class App:
    def __init__(self, db, clock, data_dir):
        self.db = db
        self.clock = clock
        self.outbox = Outbox(data_dir)

    def handle(self, method, path, session, raw_body):
        """Return (status, reply). Each request is a single database transaction."""
        for route_method, pattern, access, function in ROUTES:
            match = re.fullmatch(pattern, path)
            if match and route_method == method:
                break
        else:
            raise NotFound("No such endpoint")

        with self.db.transaction() as conn:
            request = Request(conn, self.outbox, self.clock.now(), {}, session)
            # Check who is calling before looking at what they sent.
            if access != ANYONE:
                request.member = auth.member_for_session(conn, session, request.now)
                if access == TREASURER and not request.member["treasurer"]:
                    raise Forbidden("Only a treasurer can do that")
            if method == "POST":
                request.body = _parse(raw_body)
            return function(request, *map(int, match.groups()))


def _parse(raw_body):
    if not raw_body.strip():
        return {}
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise Refused("The body is not valid JSON") from None
    if not isinstance(data, dict):
        raise Refused("The body must be a JSON object")
    return data


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drops clients that stall

    def do_GET(self):
        self._serve()

    do_POST = do_DELETE = do_GET

    def _serve(self):
        try:
            raw_body = self._read_body()
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            status, reply = self.server.app.handle(
                self.command, urlsplit(self.path).path, session, raw_body)
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "Something went wrong on the server"}
        self._reply(status, reply)

    def _read_body(self):
        length = self.headers.get("Content-Length", "0")
        if not re.fullmatch(r"[0-9]{1,10}", length):
            raise Refused("Bad Content-Length")
        if int(length) > MAX_BODY:
            raise Refused("The body is too large", status=413)
        return self.rfile.read(int(length))

    def _reply(self, status, reply):
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library (e.g. unknown method) are JSON too."""
        # It uses 501 for an unknown method, which is really the caller's mistake.
        self._reply(405 if code == 501 else code, {"error": message or "Bad request"})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)
