"""HTTP: which address does what, and who may call it. The rules themselves live elsewhere."""
import json
import logging
import re
import time
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from . import audit, auth, members, trips, validate
from .errors import Refused

MAX_BODY = 64 * 1024
LOGIN_REPLY_SECONDS = 0.25  # same for members and strangers
ID = r"(\d{1,12})"
ROUTES = []


def route(method, pattern, who="member"):
    """who: 'anyone', 'member' (logged in) or 'organiser'."""
    def register(function):
        ROUTES.append((method, re.compile(pattern), who, function))
        return function
    return register


@route("GET", "/health", "anyone")
def health(app, req):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(app, req):
    auth.request_link(app, req.body.get("email"))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", "anyone")
def login(app, req):
    return 200, auth.log_in(app, req.body.get("token"))


@route("POST", "/logout")
def logout(app, req):
    auth.log_out(app, req.authorization)
    return 200, {}


@route("POST", "/logout/everywhere")
def logout_everywhere(app, req):
    auth.log_out_everywhere(app, req.member["id"])
    return 200, {}


@route("GET", "/members", "organiser")
def member_list(app, req):
    return 200, {"members": members.listing(app, req.wants("removed"))}


@route("POST", "/members", "organiser")
def member_add(app, req):
    return 201, {"id": members.add(app, req.member, req.body)}


@route("PATCH", f"/members/{ID}", "organiser")
def member_update(app, req, member_id):
    members.update(app, req.member, member_id, req.body)
    return 200, {}


@route("DELETE", f"/members/{ID}", "organiser")
def member_remove(app, req, member_id):
    members.remove(app, req.member, member_id)
    return 200, {}


@route("GET", "/trips")
def trip_list(app, req):
    return 200, {"trips": trips.listing(app, req.member, req.wants("past"))}


@route("POST", "/trips", "organiser")
def trip_add(app, req):
    return 201, {"id": trips.create(app, req.member, req.body)}


@route("GET", f"/trips/{ID}")
def trip_get(app, req, trip_id):
    return 200, trips.detail(app, req.member, trip_id)


@route("PATCH", f"/trips/{ID}", "organiser")
def trip_update(app, req, trip_id):
    trips.update(app, req.member, trip_id, req.body)
    return 200, {}


@route("POST", f"/trips/{ID}/cancel", "organiser")
def trip_cancel(app, req, trip_id):
    trips.cancel(app, req.member, trip_id, req.body)
    return 200, {}


def _subject(app, req):
    """Who a booking call is about: yourself, or (organisers only) whoever member_id names."""
    member_id = req.body.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == req.member["id"]):
        return req.member
    if not req.member["organiser"]:
        raise Refused("Only an organiser can do that for someone else", 403)
    return members.get_active(app, validate.whole_number(member_id, "member_id"))


@route("POST", f"/trips/{ID}/signup")
def signup(app, req, trip_id):
    validate.only(req.body, "member_id", "guest_name")
    return 200, app.bookings.sign_up(req.member, _subject(app, req), trip_id, req.body)


@route("POST", f"/trips/{ID}/dropout")
def dropout(app, req, trip_id):
    validate.only(req.body, "member_id")
    return 200, app.bookings.drop_out(req.member, _subject(app, req), trip_id)


@route("POST", f"/trips/{ID}/accept")
def accept(app, req, trip_id):
    validate.only(req.body, "member_id")
    return 200, app.bookings.accept(req.member, _subject(app, req), trip_id)


@route("GET", "/log", "organiser")
def log(app, req):
    return 200, {"entries": audit.entries(app)}


@route("GET", "/mail/failures", "organiser")
def mail_failures(app, req):
    return 200, {"failures": app.mail.failures()}


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None  # set by app.py

    def _handle(self):
        started = time.monotonic()
        url = urlsplit(self.path)
        try:
            body = self._read_body()  # first, so a refusal never leaves it unread
            status, reply = self._dispatch(url, body)
        except Refused as refused:
            status, reply = refused.status, {"error": str(refused)}
        except Exception:
            logging.exception("error handling %s %s", self.command, url.path)
            status, reply = 500, {"error": "Something went wrong on the server"}
        if self.command != "GET":
            login = url.path == "/login/request"
            self.app.mail.flush(LOGIN_REPLY_SECONDS if login else 1.0)
            if login:
                time.sleep(max(0, started + LOGIN_REPLY_SECONDS - time.monotonic()))
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _handle

    def _dispatch(self, url, body):
        path = url.path.rstrip("/") or "/"
        matches = [(m, who, fn, found) for m, pattern, who, fn in ROUTES
                   if (found := pattern.fullmatch(path))]
        if not matches:
            raise Refused("There is nothing at that address", 404)
        for method, who, function, found in matches:
            if method == self.command:
                break
        else:
            raise Refused("That method is not allowed here", 405)
        self.query = parse_qs(url.query)
        self.authorization = self.headers.get("Authorization")
        self.body = body
        app = self.app
        if path != "/health":
            with app.db.transaction():
                app.bookings.catch_up()  # so the answer matches the clock
        with app.db.transaction():
            self.member = None
            if who != "anyone":
                self.member = auth.member_for(app, self.authorization)
                if who == "organiser" and not self.member["organiser"]:
                    raise Refused("Only organisers can do that", 403)
            result = function(app, self, *map(int, found.groups()))
            if self.command != "GET":
                app.bookings.send_reminders()  # anyone who just got a place late
        return result

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused("Bad Content-Length")
        if not 0 <= length <= MAX_BODY:
            raise Refused("The request is too large", 413)
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused("The request body is not valid JSON")
        if not isinstance(body, dict):
            raise Refused("The request body must be a JSON object")
        return body

    def wants(self, name):
        return self.query.get(name, [""])[0].lower() in ("1", "true", "yes")

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        self._reply(code, {"error": message or "Bad request"})

    def log_message(self, *args):
        pass  # only problems are logged
