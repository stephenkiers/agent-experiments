"""The HTTP side: routing, who may call what, and JSON in and out."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler

from . import accounts, trips
from .errors import Refused, bad_request, not_found

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who, status=200):
    """Register a handler. `{id}` in the pattern matches a number."""
    regex = re.compile(pattern.replace("{id}", r"([0-9]{1,18})"))

    def register(handler):
        ROUTES.append((method, regex, who, status, handler))
        return handler

    return register


# Each handler gets a request context `r`; whatever it returns is the reply body.

@route("GET", "/health", ANYONE)
def health(r):
    return {"ok": True}


@route("POST", "/login/request", ANYONE)
def request_login(r):
    accounts.request_login(r.conn, r.now, r.body)


@route("POST", "/login", ANYONE)
def log_in(r):
    return accounts.log_in(r.conn, r.now, r.body)


@route("POST", "/logout", MEMBER)
def log_out(r):
    accounts.log_out(r.conn, r.session)


@route("GET", "/members", ORGANISER)
def list_members(r):
    return accounts.list_members(r.conn)


@route("POST", "/members", ORGANISER, status=201)
def add_member(r):
    return accounts.add_member(r.conn, r.body)


@route("PATCH", "/members/{id}", ORGANISER)
def update_member(r, member_id):
    accounts.update_member(r.conn, member_id, r.body)


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(r, member_id):
    accounts.remove_member(r.conn, r.now, member_id)


@route("GET", "/trips", MEMBER)
def list_trips(r):
    return trips.list_trips(r.conn, r.member)


@route("POST", "/trips", ORGANISER, status=201)
def create_trip(r):
    return trips.create_trip(r.conn, r.now, r.body)


@route("GET", "/trips/{id}", MEMBER)
def get_trip(r, trip_id):
    return trips.get_trip(r.conn, r.member, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(r, trip_id):
    trips.update_trip(r.conn, r.now, trip_id, r.body)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(r, trip_id):
    trips.cancel_trip(r.conn, r.now, trip_id)


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(r, trip_id):
    return trips.sign_up(r.conn, r.now, r.member, trip_id)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(r, trip_id):
    trips.drop_out(r.conn, r.now, r.member, trip_id)


class Context:
    def __init__(self, conn, now, body, session):
        self.conn = conn
        self.now = now
        self.body = body
        self.session = session
        self.member = None


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drops stalled connections

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "Something went wrong on the server"}
        # Write the mail before replying, so it is there when the caller looks.
        self.server.outbox.flush()
        self._reply(status, reply)

    def _dispatch(self):
        # Read the body first: before the transaction, as the network may be slow,
        # and even for refusals, so the connection closes cleanly.
        body = self._read_body()
        path = self.path.split("?", 1)[0]
        path_found = False
        for method, regex, who, status, handler in ROUTES:
            match = regex.fullmatch(path)
            if not match:
                continue
            path_found = True
            if method == self.command:
                break
        else:
            if path_found:
                raise Refused(405, "Method not allowed")
            raise not_found("No such address")

        with self.server.db.transaction() as conn:
            context = Context(conn, self.server.clock.now(), body, self._session())
            if who != ANYONE:
                context.member = accounts.member_for_session(conn, context.now, context.session)
                if who == ORGANISER and not context.member["organiser"]:
                    raise Refused(403, "Only an organiser can do that")
            reply = handler(context, *(int(group) for group in match.groups()))
        return status, reply or {}

    def _session(self):
        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        return session.strip() if scheme.lower() == "bearer" else ""

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise bad_request("Bad Content-Length") from None
        if length < 0:
            raise bad_request("Bad Content-Length")
        if length > MAX_BODY:
            raise Refused(413, "Request body too large")
        if not length:
            return {}
        try:
            body = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            raise bad_request("The body is not valid JSON") from None
        if not isinstance(body, dict):
            raise bad_request("The body must be a JSON object")
        return body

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
        self._reply(code, {"error": message or "Bad request"})

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)
