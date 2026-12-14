"""HTTP: routing, who may call what, and JSON in and out."""

import json
import logging
import re
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth, members, trips
from .errors import Refused

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ID = r"(\d{1,15})"

ROUTES = [
    ("GET", r"/health", ANYONE, lambda request: (200, {"ok": True})),
    ("POST", r"/login/request", ANYONE, auth.request_link),
    ("POST", r"/login", ANYONE, auth.log_in),
    ("GET", r"/members", ORGANISER, members.list_all),
    ("POST", r"/members", ORGANISER, members.add),
    ("DELETE", rf"/members/{ID}", ORGANISER, members.remove),
    ("GET", r"/trips", MEMBER, trips.list_all),
    ("POST", r"/trips", ORGANISER, trips.create),
    ("GET", rf"/trips/{ID}", MEMBER, trips.show),
    ("PATCH", rf"/trips/{ID}", ORGANISER, trips.update),
    ("POST", rf"/trips/{ID}/cancel", ORGANISER, trips.cancel),
    ("POST", rf"/trips/{ID}/signup", MEMBER, trips.sign_up),
    ("POST", rf"/trips/{ID}/dropout", MEMBER, trips.drop_out),
]


@dataclass
class Request:
    """What a route handler is given. `member` is None on public routes."""

    db: object
    now: int
    body: dict
    member: object


def _find_route(method, path):
    path_exists = False
    for route_method, pattern, access, handler in ROUTES:
        match = re.fullmatch(pattern, path)
        if match:
            if route_method == method:
                return access, handler, [int(part) for part in match.groups()]
            path_exists = True
    if path_exists:
        raise Refused(405, "method not allowed")
    raise Refused(404, "not found")


def _parse(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "the body is not valid JSON") from None
    if not isinstance(body, dict):
        raise Refused(400, "the body must be a JSON object")
    return body


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many members may click at once when a trip opens

    def __init__(self, address, database, clock, outbox):
        super().__init__(address, Handler)
        self.database = database
        self.clock = clock
        self.outbox = outbox


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # give up on clients that stop sending

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refused:
            status, reply = refused.status, {"error": refused.message}
        except Exception:
            logging.exception("error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "something went wrong"}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _dispatch(self):
        raw = self._read_body()
        access, handler, ids = _find_route(self.command, self.path.split("?")[0])
        now = self.server.clock.now()
        with self.server.database.transaction() as db:
            member = None
            if access != ANYONE:
                member = auth.member_for(db, self.headers.get("Authorization"), now)
                if access == ORGANISER and not member["organiser"]:
                    raise Refused(403, "only organisers can do that")
            result = handler(Request(db, now, _parse(raw), member), *ids)
        self.server.outbox.flush()
        return result

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            raise Refused(400, "bad Content-Length")
        if length > MAX_BODY:
            raise Refused(413, "the body is too large")
        return self.rfile.read(length)

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library itself are JSON too."""
        self._reply(code, {"error": message or "bad request"})
