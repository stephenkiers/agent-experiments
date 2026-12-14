"""HTTP: routing, who may call what, and JSON in and out."""

import json
import logging
import re
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import auth, claims, clock, mail, members
from .errors import Refused

MAX_BODY = 64 * 1024
ANYONE, MEMBER, TREASURER = "anyone", "member", "treasurer"
ID = r"([0-9]{1,18})"

ROUTES = [
    ("GET", r"/health", ANYONE, lambda req: (200, {"ok": True})),
    ("POST", r"/login/request", ANYONE, auth.request_link),
    ("POST", r"/login", ANYONE, auth.log_in),
    ("POST", r"/logout", MEMBER, auth.log_out),
    ("GET", r"/members", TREASURER, members.list_members),
    ("POST", r"/members", TREASURER, members.add),
    ("DELETE", rf"/members/{ID}", TREASURER, members.remove),
    ("GET", r"/claims", MEMBER, claims.list_claims),
    ("POST", r"/claims", MEMBER, claims.submit),
    ("GET", rf"/claims/{ID}", MEMBER, claims.show),
    ("POST", rf"/claims/{ID}/approve", TREASURER, claims.approve),
    ("POST", rf"/claims/{ID}/reject", TREASURER, claims.reject),
    ("POST", rf"/claims/{ID}/paid", TREASURER, claims.mark_paid),
]


@dataclass
class Request:
    """What a route handler gets to work with."""

    db: object
    now: object
    body: dict
    authorization: str
    member: object = None
    outbox: list = field(default_factory=list)  # sent only if the request succeeds


def find_route(method, path):
    path_exists = False
    for route_method, pattern, access, handler in ROUTES:
        match = re.fullmatch(pattern, path)
        if match:
            path_exists = True
            if route_method == method:
                return access, handler, [int(group) for group in match.groups()]
    if path_exists:
        raise Refused(405, "That method is not allowed here")
    raise Refused(404, "Not found")


def parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "The request body is not valid JSON") from None
    if not isinstance(body, dict):
        raise Refused(400, "The request body must be a JSON object")
    return body


def handle(store, method, path, authorization, raw_body):
    access, handler, params = find_route(method, path)
    with store.transaction() as db:
        req = Request(db, clock.now(store.data_dir), {}, authorization)
        # Check who is calling before looking at anything they sent.
        if access != ANYONE:
            req.member = auth.member_for(db, authorization, req.now)
            if access == TREASURER and not req.member["treasurer"]:
                raise Refused(403, "Only a treasurer can do that")
        req.body = parse_body(raw_body)
        status, reply = handler(req, *params)
    for email in req.outbox:
        try:
            mail.send(store.data_dir, email)
        except OSError:
            # The change is already saved, so reporting failure would mislead the caller.
            logging.exception("Could not write a %r email", email.kind)
    return status, reply


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def do_GET(self):
        self._serve()

    do_POST = do_DELETE = do_PUT = do_PATCH = do_GET

    def _serve(self):
        try:
            raw = self._read_body()
            status, reply = handle(
                self.server.store, self.command, urlsplit(self.path).path,
                self.headers.get("Authorization", ""), raw,
            )
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Request failed")
            status, reply = 500, {"error": "Something went wrong on our side"}
        self._reply(status, reply)

    def _read_body(self):
        if "Transfer-Encoding" in self.headers:
            raise Refused(411, "Send a Content-Length")
        length = self.headers.get("Content-Length", "0").strip()
        if not re.fullmatch(r"[0-9]{1,10}", length):
            raise Refused(400, "Bad Content-Length")
        if int(length) > MAX_BODY:
            raise Refused(413, "The request body is too large")
        return self.rfile.read(int(length))

    def _reply(self, status, reply):
        payload = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """Keep the standard library's own refusals in JSON too."""
        self._reply(code, {"error": message or "Bad request"})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, store):
        self.store = store
        super().__init__(address, Handler)


def make_server(port, store):
    return Server(("127.0.0.1", port), store)
