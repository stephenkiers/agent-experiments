"""The HTTP side: routing, who may call what, and JSON in and out."""
import json
import logging
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth, bookings, members, records, trips
from .errors import Refused

MAX_BODY = 64 * 1024
log = logging.getLogger("club")


class Call:
    """One request, as the handlers below see it."""

    def __init__(self, op, user, body, query, ids, session):
        self.op, self.user, self.body = op, user, body
        self.query, self.ids, self.session = query, ids, session

    def target_member(self):
        """Who a booking call is about: yourself, or for organisers, `member_id`."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user["id"]
        if not self.user["organiser"]:
            raise Refused(403, "Only an organiser can do that for someone else.")
        if type(member_id) is not int or not self.op.one(
                "SELECT 1 FROM members WHERE id=? AND active=1", member_id):
            raise Refused(404, "There is no such member.")
        return member_id

    def flag(self, name):
        value = self.body.get(name, False)
        if not isinstance(value, bool):
            raise Refused(400, f"{name} must be true or false.")
        return value

    def number(self, name):
        value = self.query.get(name)
        if value is None:
            return None
        if not re.fullmatch(r"\d{1,18}", value):
            raise Refused(400, f"{name} must be a number.")
        return int(value)


def _guest_name(call):
    value = call.body.get("guest_name")
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise Refused(400, "guest_name must be your guest's name.")
    return " ".join(value.split())


def sign_up(c):
    return bookings.sign_up(c.op, c.user, c.target_member(), c.ids[0], _guest_name(c))


def drop_out(c):
    return bookings.drop_out(c.op, c.user, c.target_member(), c.ids[0], c.flag("guest_only"))


def accept(c):
    return bookings.accept(c.op, c.user, c.target_member(), c.ids[0], c.flag("without_guest"))


def list_trips(c):
    past = (c.query.get("past") or c.query.get("include_past") or "").lower()
    return trips.listing(c.op, c.user, past in ("1", "true", "yes"))


def me(c):
    return {"member_id": c.user["id"], "name": c.user["name"], "email": c.user["email"],
            "phone": c.user["phone"], "organiser": bool(c.user["organiser"])}


ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ID = r"(\d{1,18})"

# method, path, who may call it, success status, handler
ROUTES = [
    ("GET", "/health", ANYONE, 200, lambda c: {"ok": True}),
    ("POST", "/login/request", ANYONE, 200,
     lambda c: auth.request_link(c.op, c.body.get("email"))),
    ("POST", "/login", ANYONE, 200, lambda c: auth.log_in(c.op, c.body.get("token"))),
    ("POST", "/logout", MEMBER, 200, lambda c: auth.log_out(c.op, c.session)),
    ("POST", "/logout/all", MEMBER, 200,
     lambda c: auth.log_out_everywhere(c.op, c.user["id"])),
    ("GET", "/me", MEMBER, 200, me),
    ("GET", "/members", ORGANISER, 200, lambda c: members.listing(c.op)),
    ("POST", "/members", ORGANISER, 201, lambda c: members.add(c.op, c.user, c.body)),
    ("PATCH", f"/members/{ID}", ORGANISER, 200,
     lambda c: members.update(c.op, c.user, c.ids[0], c.body)),
    ("DELETE", f"/members/{ID}", ORGANISER, 200,
     lambda c: members.remove(c.op, c.user, c.ids[0])),
    ("GET", "/trips", MEMBER, 200, list_trips),
    ("POST", "/trips", ORGANISER, 201, lambda c: trips.create(c.op, c.user, c.body)),
    ("GET", f"/trips/{ID}", MEMBER, 200,
     lambda c: trips.view(c.op, c.user, trips.find(c.op, c.ids[0]), full=True)),
    ("PATCH", f"/trips/{ID}", ORGANISER, 200,
     lambda c: trips.update(c.op, c.user, c.ids[0], c.body)),
    ("POST", f"/trips/{ID}/cancel", ORGANISER, 200,
     lambda c: trips.cancel(c.op, c.user, c.ids[0])),
    ("POST", f"/trips/{ID}/signup", MEMBER, 200, sign_up),
    ("POST", f"/trips/{ID}/dropout", MEMBER, 200, drop_out),
    ("POST", f"/trips/{ID}/accept", MEMBER, 200, accept),
    ("GET", "/log", ORGANISER, 200,
     lambda c: records.activity(c.op, c.number("trip_id"), c.number("member_id"))),
    ("GET", "/mail/failures", ORGANISER, 200, lambda c: records.mail_failures(c.op)),
]


class Handler(BaseHTTPRequestHandler):
    server_version = "club"
    timeout = 30

    def log_message(self, *args):
        pass   # request lines are not worth keeping; errors go to the error file

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length.") from None
        if length < 0 or length > MAX_BODY:
            raise Refused(413, "The request is too large.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The request body must be a JSON object.")
        return body

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as exc:
            status, reply = exc.status, {"error": exc.message}
        except Exception:
            log.exception("Error handling %s %s", self.command,
                          urllib.parse.urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong."}
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _dispatch(self):
        url = urllib.parse.urlsplit(self.path)
        body = self._read_body()
        known_path = False
        for method, pattern, who, status, handler in ROUTES:
            match = re.fullmatch(pattern, url.path)
            if not match:
                continue
            known_path = True
            if method != self.command:
                continue
            ids = [int(group) for group in match.groups()]
            query = dict(urllib.parse.parse_qsl(url.query))
            app = self.server.app
            if url.path == "/health":
                return status, handler(None)
            app.tick()      # so that the request sees everything that is already due
            header = self.headers.get("Authorization", "")
            session = header[7:].strip() if header.startswith("Bearer ") else ""
            with app.operation() as op:
                user = None
                if who != ANYONE:
                    user = auth.member_for(op, session)
                    if who == ORGANISER and not user["organiser"]:
                        raise Refused(403, "Only an organiser can do that.")
                reply = handler(Call(op, user, body, query, ids, session))
            if self.command != "GET":
                app.mailer.nudge(wait=True)
            return status, reply
        if known_path:
            raise Refused(405, "That method is not allowed here.")
        raise Refused(404, "Not found.")

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _handle


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port, app):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)

    def handle_error(self, request, client_address):
        log.exception("Connection error")
