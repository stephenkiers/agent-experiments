"""The HTTP endpoints: JSON in, JSON out."""
import json
import logging
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import audit, auth, bookings, mailer, members, transfer, trips, validate
from .errors import Refused, bad_input, forbidden, not_found

MAX_BODY = 100_000
MAIL_WAIT = 1.0     # longest a reply waits for its email to be sent
LOGIN_TIME = 0.25   # every login-link request takes this long, member or not

ROUTES = []


def route(method, pattern, access="member"):
    """Register a handler. `access` is "public", "member" or "organiser"."""
    def register(function):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,18})") + r"\Z")
        ROUTES.append((method, regex, access, function))
        return function
    return register


class Call:
    """What a handler may use: the transaction, the caller and the request."""

    def __init__(self, tx, member, body, query, headers):
        self.tx, self.member, self.body, self.query, self.headers = tx, member, body, query, headers

    def subject(self):
        """The member an action is about: the caller, or whoever an organiser names."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.member["id"]:
            return self.member
        if not self.member["organiser"]:
            raise forbidden("Only an organiser can do that for someone else.")
        return members.active(self.tx, member_id)


@route("GET", "/health", "public")
def health(call):
    return {"ok": True}


@route("POST", "/login/request", "public")
def login_request(call):
    auth.request_link(call.tx, call.body)
    return {}


@route("POST", "/login", "public")
def login(call):
    return auth.log_in(call.tx, call.body)


@route("POST", "/logout")
def logout(call):
    auth.log_out(call.tx, call.headers)
    return {}


@route("POST", "/logout/all")
def logout_all(call):
    auth.log_out_everywhere(call.tx, call.member["id"])
    return {}


@route("GET", "/members", "organiser")
def list_members(call):
    return {"members": members.listing(call.tx)}


@route("POST", "/members", "organiser")
def add_member(call):
    return 201, {"id": members.add(call.tx, call.member, call.body)}


@route("PATCH", "/members/{id}", "organiser")
def change_member(call, member_id):
    members.change(call.tx, call.member, member_id, call.body)
    return {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(call, member_id):
    members.remove(call.tx, call.member, member_id)
    return {}


@route("GET", "/trips")
def list_trips(call):
    past = call.query.get("past", [""])[-1].lower() == "true"
    return {"trips": trips.upcoming(call.tx, call.member, include_past=past)}


@route("POST", "/trips", "organiser")
def create_trip(call):
    return 201, {"id": trips.create(call.tx, call.member, call.body)}


@route("GET", "/trips/{id}")
def show_trip(call, trip_id):
    return trips.view(call.tx, trips.get(call.tx, trip_id), call.member, with_people=True)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(call, trip_id):
    trips.change(call.tx, call.member, trip_id, call.body)
    return {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(call, trip_id):
    trips.cancel(call.tx, call.member, trip_id)
    return {}


@route("POST", "/trips/{id}/signup")
def sign_up(call, trip_id):
    trip, member = trips.get(call.tx, trip_id), call.subject()
    guest = call.body.get("guest_name")
    if guest is not None:
        guest = validate.text(guest, "guest_name", 100)
    bookings.sign_up(call.tx, trip, member, call.member, guest)
    return bookings.state(call.tx, trip_id, member["id"])


@route("POST", "/trips/{id}/accept")
def accept(call, trip_id):
    trip, member = trips.get(call.tx, trip_id), call.subject()
    bookings.accept(call.tx, trip, member, call.member)
    return bookings.state(call.tx, trip_id, member["id"])


@route("POST", "/trips/{id}/dropout")
def drop_out(call, trip_id):
    trip, member = trips.get(call.tx, trip_id), call.subject()
    guest_only = validate.boolean(call.body.get("guest_only", False), "guest_only")
    bookings.drop_out(call.tx, trip, member, call.member, guest_only)
    return bookings.state(call.tx, trip_id, member["id"])


@route("GET", "/log", "organiser")
def read_log(call):
    return {"log": audit.entries(call.tx)}


@route("GET", "/mail/failures", "organiser")
def mail_failures(call):
    return {"failures": mailer.failures(call.tx)}


@route("GET", "/export", "organiser")
def export(call):
    return transfer.export(call.tx)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds a slow or silent client may hold a connection

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_DELETE = do_PUT = do_GET

    def _handle(self):
        started = time.monotonic()
        try:
            status, reply, function = self._dispatch()
        except Refused as refusal:
            self._reply(refusal.status, {"error": refusal.code, "message": refusal.message})
            return
        except Exception:
            logging.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            self._reply(500, {"error": "server_error", "message": "Something went wrong."})
            return
        if function is login_request:
            self.server.mailer.wait_for_first_attempts(LOGIN_TIME)
            time.sleep(max(0, started + LOGIN_TIME - time.monotonic()))
        elif self.command != "GET":
            self.server.mailer.wait_for_first_attempts(MAIL_WAIT)
        self._reply(status, reply)

    def _dispatch(self):
        url = urlsplit(self.path)
        for method, regex, access, function in ROUTES:
            match = regex.match(url.path)
            if method == self.command and match:
                break
        else:
            raise not_found("There is nothing at that address.")
        method_of_login = self.server.auth
        if function in (login_request, login) and not method_of_login.login_routes:
            raise not_found("Log in through the national login.")
        body = self._body()
        ids = [int(part) for part in match.groups()]
        # The reply is sent only after the transaction has been committed.
        with self.server.store.transaction() as tx:
            member = None
            if access != "public":
                member = method_of_login.identify(tx, self.headers)
                if access == "organiser" and not member["organiser"]:
                    raise forbidden()
            result = function(Call(tx, member, body, parse_qs(url.query), self.headers), *ids)
        status, reply = result if isinstance(result, tuple) else (200, result)
        return status, reply, function

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise bad_input("Bad Content-Length.") from None
        if not 0 <= length <= MAX_BODY:
            raise bad_input("The request is too large.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise bad_input("The request body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise bad_input("The request body must be a JSON object.")
        return body

    def _reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors found by http.server itself are JSON too."""
        self.close_connection = True
        self._reply(code, {"error": "bad_request", "message": message or "Bad request."})

    def log_message(self, format, *args):
        pass  # request lines can carry personal details; errors are logged above


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port, store, mailer_, auth_method):
        self.store, self.mailer, self.auth = store, mailer_, auth_method
        super().__init__(("127.0.0.1", port), Handler)
