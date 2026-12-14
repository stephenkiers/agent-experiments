"""HTTP: routing, who may call what, and JSON in and out."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, trips
from .clock import to_iso
from .errors import Refused, bad_request, not_found

MAX_BODY = 64 * 1024
ROUTES = []  # (method, path pattern, who, function)


def route(method, path, who="member"):
    """`who` is 'anyone', 'member' (logged in) or 'organiser'."""
    def add(function):
        ROUTES.append((method, re.compile(path.replace("{id}", r"([0-9]{1,15})")), who, function))
        return function
    return add


class Request:
    def __init__(self, member, session, data, query):
        self.member, self.session, self.data, self.query = member, session, data, query

    def subject(self, app):
        """Who a booking is for: the caller, or with `member_id` someone an organiser acts for."""
        member_id = self.data.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == self.member["id"]):
            return self.member
        if not self.member["organiser"]:
            raise Refused(403, "organisers_only", "Only an organiser can do this for someone else.")
        member = members.get(app, member_id)
        if not member["active"]:
            raise Refused(409, "member_removed", "That person is no longer a member.")
        return member


@route("GET", "/health", "anyone")
def health(app, req):
    return 200, {"status": "ok"}


@route("POST", "/login/request", "anyone")
def login_request(app, req):
    members.request_link(app, req.data)
    return 200, {}


@route("POST", "/login", "anyone")
def login(app, req):
    return 200, members.log_in(app, req.data)


@route("POST", "/logout")
def logout(app, req):
    members.log_out(app, req.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(app, req):
    members.log_out_everywhere(app, req.member["id"])
    return 200, {}


@route("GET", "/members", "organiser")
def list_members(app, req):
    return 200, {"members": members.listing(app)}


@route("POST", "/members", "organiser")
def add_member(app, req):
    return 201, {"id": members.add(app, req.member, req.data)}


@route("PATCH", "/members/{id}", "organiser")
def change_member(app, req, member_id):
    members.change(app, req.member, member_id, req.data)
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(app, req, member_id):
    members.switch_off(app, req.member, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(app, req):
    include_past = req.query.get("past") == ["true"]
    return 200, {"trips": trips.listing(app, req.member, include_past)}


@route("POST", "/trips", "organiser")
def create_trip(app, req):
    return 201, {"id": trips.create(app, req.member, req.data)}


@route("GET", "/trips/{id}")
def show_trip(app, req, trip_id):
    bookings.settle(app, trip_id)
    return 200, trips.detail(app, trip_id, req.member)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(app, req, trip_id):
    trips.change(app, req.member, trip_id, req.data)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(app, req, trip_id):
    trips.cancel(app, req.member, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def sign_up(app, req, trip_id):
    return 200, bookings.sign_up(app, req.member, req.subject(app), trip_id, req.data.get("guest_name"))


@route("POST", "/trips/{id}/dropout")
def drop_out(app, req, trip_id):
    return 200, bookings.drop_out(app, req.member, req.subject(app), trip_id)


@route("POST", "/trips/{id}/accept")
def accept(app, req, trip_id):
    return 200, bookings.accept(app, req.member, req.subject(app), trip_id)


@route("DELETE", "/trips/{id}/guest")
def remove_guest(app, req, trip_id):
    return 200, bookings.remove_guest(app, req.member, req.subject(app), trip_id)


@route("GET", "/log", "organiser")
def history(app, req):
    rows = app.db.all("SELECT * FROM log ORDER BY id")
    return 200, {"log": [{"at": to_iso(r["at"]), "by": r["actor"], "action": r["action"],
                          "member": r["member"], "trip_id": r["trip_id"]} for r in rows]}


@route("GET", "/mail/failures", "organiser")
def mail_failures(app, req):
    return 200, {"failures": app.mailer.failures()}


def dispatch(app, method, target, authorization, raw_body):
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    allowed = False
    for route_method, pattern, who, function in ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        allowed = True
        if route_method != method:
            continue
        data = _parse(raw_body)
        with app.db.transaction():
            member = session = None
            if who != "anyone":
                scheme, _, session = authorization.partition(" ")
                member = members.for_session(app, session.strip() if scheme.lower() == "bearer" else "")
                session = session.strip()
                if who == "organiser" and not member["organiser"]:
                    raise Refused(403, "organisers_only", "Only an organiser can do this.")
            request = Request(member, session, data, parse_qs(url.query))
            return function(app, request, *(int(g) for g in match.groups()))
    if allowed:
        raise Refused(405, "method_not_allowed", "That cannot be done here.")
    raise not_found("address")


def _parse(raw):
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
        json.dumps(data, ensure_ascii=False).encode("utf-8")  # rejects lone surrogates
    except (ValueError, RecursionError):
        raise bad_request("The request body is not valid JSON.") from None
    if not isinstance(data, dict):
        raise bad_request("The request body must be a JSON object.")
    return data


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None  # set by app.py

    def _handle(self):
        try:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise bad_request("Bad Content-Length.") from None
            if not 0 <= length <= MAX_BODY:
                raise Refused(413, "too_large", "The request is too large.")
            body = self.rfile.read(length)
            status, reply = dispatch(
                self.app, self.command, self.path, self.headers.get("Authorization", ""), body)
        except Refused as e:
            status, reply = e.status, {"error": e.code, "message": e.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
        # Only wait for the local outbox. A real mail service may be slow, and waiting for a login
        # email would show, by the delay, that the address is a member's.
        self.app.mailer.wake(wait=self.app.default_sender)
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _reply(self, status, reply):
        payload = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """The standard library's own refusals, as JSON too."""
        self._reply(code, {"error": "bad_request", "message": message or "Bad request."})

    def log_message(self, format, *args):
        pass
