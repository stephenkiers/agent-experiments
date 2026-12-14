"""HTTP: routing, reading requests, writing JSON replies."""
import json
import logging
import re
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from . import auth, history, members, trips
from .errors import Refused

MAX_BODY = 1024 * 1024  # room for a member list to import
ID = r"(\d{1,15})"

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"


@dataclass
class Call:
    """What a handler gets besides the context."""

    body: dict
    query: dict
    session: str
    ids: list


# (method, path, who may call, success status, handler(context, call))
ROUTES = [
    ("POST", "/login/request", ANYONE, 200, lambda x, c: auth.request_link(x, c.body)),
    ("POST", "/login", ANYONE, 200, lambda x, c: auth.log_in(x, c.body)),
    ("POST", "/logout", MEMBER, 200, lambda x, c: auth.log_out(x, c.session)),
    ("GET", "/me", MEMBER, 200, lambda x, c: members.profile(x.actor)),
    ("GET", "/members", ORGANISER, 200, lambda x, c: members.listing(x)),
    ("POST", "/members", ORGANISER, 201, lambda x, c: members.add(x, c.body)),
    ("POST", "/members/import", ORGANISER, 200, lambda x, c: members.import_members(x, c.body)),
    ("PATCH", f"/members/{ID}", MEMBER, 200, lambda x, c: members.update(x, *c.ids, c.body)),
    ("DELETE", f"/members/{ID}", ORGANISER, 200, lambda x, c: members.remove(x, *c.ids)),
    ("POST", f"/members/{ID}/signout", MEMBER, 200,
     lambda x, c: members.sign_out_everywhere(x, *c.ids)),
    ("GET", "/trips", MEMBER, 200, lambda x, c: trips.listing(x, c.query)),
    ("POST", "/trips", ORGANISER, 201, lambda x, c: trips.create(x, c.body)),
    ("GET", f"/trips/{ID}", MEMBER, 200, lambda x, c: trips.detail(x, *c.ids)),
    ("PATCH", f"/trips/{ID}", ORGANISER, 200, lambda x, c: trips.update(x, *c.ids, c.body)),
    ("POST", f"/trips/{ID}/cancel", ORGANISER, 200, lambda x, c: trips.cancel(x, *c.ids, c.body)),
    ("POST", f"/trips/{ID}/message", ORGANISER, 200,
     lambda x, c: trips.send_message(x, *c.ids, c.body)),
    ("POST", f"/trips/{ID}/signup", MEMBER, 200, lambda x, c: trips.sign_up(x, *c.ids)),
    ("POST", f"/trips/{ID}/dropout", MEMBER, 200, lambda x, c: trips.drop_out(x, *c.ids)),
    ("POST", f"/trips/{ID}/accept", MEMBER, 200, lambda x, c: trips.accept(x, *c.ids)),
    ("POST", f"/trips/{ID}/members/{ID}", ORGANISER, 200,
     lambda x, c: trips.add_member(x, *c.ids)),
    ("DELETE", f"/trips/{ID}/members/{ID}", ORGANISER, 200,
     lambda x, c: trips.take_off(x, *c.ids)),
    ("GET", "/history", ORGANISER, 200, lambda x, c: history.listing(x, c.query)),
]


def _match(method, path):
    path_exists = False
    for route_method, pattern, who, status, handler in ROUTES:
        found = re.fullmatch(pattern, path, re.ASCII)
        if found:
            path_exists = True
            if route_method == method:
                return who, status, handler, [int(part) for part in found.groups()]
    if path_exists:
        raise Refused(405, "That method is not allowed here")
    raise Refused(404, "Not found")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drop clients that stall

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_DELETE = do_PUT = do_GET

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Failed to handle %s", self.command)
            status, reply = 500, {"error": "Something went wrong"}
        self._reply(status, reply)

    def _dispatch(self):
        raw = self._read_body()
        url = urlsplit(self.path)
        app = self.server.app
        if url.path == "/health" and self.command == "GET":
            problems = app.problems()
            if problems:
                return 503, {"status": "problem", "problems": problems}
            return 200, {"status": "ok"}
        who, status, handler, ids = _match(self.command, url.path)
        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        session = session.strip() if scheme.lower() == "bearer" else ""

        # One transaction covers the permission check and the work itself.
        with app.store.transaction() as db:
            context = app.context(db)
            if who != ANYONE:
                context.actor = auth.member_for_session(context, session)
                if who == ORGANISER and not context.actor["organiser"]:
                    raise Refused(403, "Only organisers can do that")
            call = Call(_json_object(raw), dict(parse_qsl(url.query)), session, ids)
            reply = handler(context, call)
        return status, reply

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            raise Refused(400, "Bad Content-Length")
        if length > MAX_BODY:
            raise Refused(413, "Request body is too large")
        return self.rfile.read(length)

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too."""
        self._reply(code, {"error": message or "Request refused"})

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)


def _json_object(raw):
    if not raw.strip():
        return {}
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "The body must be JSON") from None
    if not isinstance(value, dict):
        raise Refused(400, "The body must be a JSON object")
    return value


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)
