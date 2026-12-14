"""HTTP: routing, who may call what, and JSON in and out."""

import json
import logging
import re
import socketserver
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import accounts, history, trips, validation
from .errors import Refused

log = logging.getLogger(__name__)

MAX_BODY = 1024 * 1024  # room to import the whole membership
ROUTES = []  # (method, path pattern, who may call, handler)

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"


class Call:
    """What a handler is given about one request."""

    def __init__(self, app, db, body, ids, query, member, session):
        self.app, self.db, self.body = app, db, body
        self.ids, self.query, self.member, self.session = ids, query, member, session

    def number(self, name):
        """A whole number from the query string, or None if absent."""
        value = self.query.get(name)
        if value is None:
            return None
        if not re.fullmatch(r"[0-9]{1,15}", value):
            raise Refused(400, f"{name} must be a number")
        return int(value)


def route(method, path, who):
    """Register a handler. It returns (status, reply); {id} matches a number."""
    pattern = re.compile(path.replace("{id}", r"([0-9]{1,15})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler

    return register


@route("GET", "/health", PUBLIC)
def health(call):
    return 200, {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(call):
    accounts.request_login(call.app, call.db, call.body)
    return 200, {}


@route("POST", "/login", PUBLIC)
def login(call):
    return 200, accounts.log_in(call.app, call.db, call.body)


@route("POST", "/logout", MEMBER)
def logout(call):
    accounts.log_out(call.db, call.session)
    return 200, {}


@route("POST", "/logout/everywhere", MEMBER)
def logout_everywhere(call):
    accounts.log_out_everywhere(call.app, call.db, call.member, call.member["id"])
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(call):
    return 200, {"members": accounts.list_members(call.db)}


@route("POST", "/members", ORGANISER)
def add_member(call):
    return 201, {"id": accounts.add_member(call.app, call.db, call.member, call.body)}


@route("POST", "/members/import", ORGANISER)
def import_members(call):
    return 200, accounts.import_members(call.app, call.db, call.member, call.body)


@route("PATCH", "/members/{id}", MEMBER)  # members may edit their own phone
def change_member(call):
    accounts.change_member(call.app, call.db, call.member, *call.ids, call.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(call):
    accounts.remove_member(call.app, call.db, call.member, *call.ids)
    return 200, {}


@route("POST", "/members/{id}/logout", ORGANISER)
def logout_member(call):
    accounts.log_out_everywhere(call.app, call.db, call.member, *call.ids)
    return 200, {}


@route("GET", "/history", ORGANISER)
def show_history(call):
    entries = history.show(
        call.db, member_id=call.number("member_id"), trip_id=call.number("trip_id"),
        before=call.number("before"),
    )
    return 200, {"history": entries}


@route("GET", "/trips", MEMBER)
def list_trips(call):
    when = call.query.get("when", "upcoming")
    return 200, {"trips": trips.list_trips(call.app, call.db, call.member, when)}


@route("POST", "/trips", ORGANISER)
def create_trip(call):
    return 201, {"id": trips.create(call.app, call.db, call.member, call.body)}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(call):
    return 200, trips.show(call.db, *call.ids, call.member)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(call):
    trips.change(call.app, call.db, call.member, *call.ids, call.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(call):
    trips.cancel(call.app, call.db, call.member, *call.ids, call.body)
    return 200, {}


@route("POST", "/trips/{id}/reinstate", ORGANISER)
def reinstate_trip(call):
    trips.reinstate(call.app, call.db, call.member, *call.ids, call.body)
    return 200, {}


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(call):
    return 200, trips.sign_up(call.app, call.db, call.member, *call.ids, call.member)


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(call):
    return 200, trips.accept(call.app, call.db, call.member, *call.ids, call.member)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(call):
    trips.drop_out(call.app, call.db, call.member, *call.ids, call.member)
    return 200, {}


# The same three actions, done by an organiser for someone else.

@route("POST", "/trips/{id}/members/{id}", ORGANISER)
def sign_member_up(call):
    trip_id, member_id = call.ids
    member = accounts.find(call.db, member_id)
    restore = validation.boolean(call.body, "restore", False)
    return 200, trips.sign_up(call.app, call.db, call.member, trip_id, member, restore)


@route("POST", "/trips/{id}/members/{id}/accept", ORGANISER)
def accept_for_member(call):
    trip_id, member_id = call.ids
    member = accounts.find(call.db, member_id)
    return 200, trips.accept(call.app, call.db, call.member, trip_id, member)


@route("DELETE", "/trips/{id}/members/{id}", ORGANISER)
def take_member_off(call):
    trip_id, member_id = call.ids
    member = accounts.find(call.db, member_id)
    trips.drop_out(call.app, call.db, call.member, trip_id, member)
    return 200, {}


def _find_route(method, path):
    path_exists = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(path)
        if match:
            if route_method == method:
                return who, handler, [int(group) for group in match.groups()]
            path_exists = True
    if path_exists:
        raise Refused(405, "that method is not allowed here")
    raise Refused(404, "not found")


class RequestHandler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drops clients that stop sending

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "something went wrong on our side"}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _dispatch(self):
        raw = self._read_body()
        url = urlsplit(self.path)
        who, handler, ids = _find_route(self.command, url.path)
        query = {name: values[-1] for name, values in parse_qs(url.query).items()}
        app = self.server.app
        with app.database.transaction() as db:
            member = session = None
            if who != PUBLIC:
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                if scheme.lower() != "bearer":
                    raise Refused(401, "you need to log in")
                session = session.strip()
                member = accounts.member_for_session(app, db, session)
                if who == ORGANISER and not member["organiser"]:
                    raise Refused(403, "only an organiser can do that")
            # Parsed after the checks above: strangers learn nothing from errors.
            result = handler(Call(app, db, self._parse(raw), ids, query, member, session))
        app.flush_mail()
        return result

    def _read_body(self):
        length = self.headers.get("Content-Length", "0")
        if not (length.isascii() and length.isdigit()):
            raise Refused(400, "bad Content-Length")
        if int(length) > MAX_BODY:
            raise Refused(413, "request body is too large")
        return self.rfile.read(int(length))

    @staticmethod
    def _parse(raw):
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "request body is not valid JSON") from None
        if not isinstance(body, dict):
            raise Refused(400, "request body must be a JSON object")
        return body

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
        """Errors raised by the base class are JSON too."""
        self._reply(code, {"error": message or "bad request"})

    def log_message(self, format, *args):
        log.info("%s %s", self.address_string(), format % args)


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # many members may arrive when a trip opens

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, RequestHandler)

    def server_bind(self):
        # HTTPServer's version looks up our host name, which can stall startup.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]
