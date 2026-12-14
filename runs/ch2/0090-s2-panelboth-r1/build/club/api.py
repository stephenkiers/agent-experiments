"""The HTTP endpoints: routing, permissions and JSON. The rules live in the other modules."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, mail, members, reminders, transfer, trips, validate
from .context import unit_of_work
from .errors import Refused, invalid, not_allowed, not_found

MAX_BODY = 64 * 1024
ROUTES = []  # (method, path pattern, who, handler)


def route(method, path, who="member"):
    """who: "open" (no login), "member" or "organiser". {id} in the path is a number."""
    pattern = re.compile("^" + path.replace("{id}", r"(\d{1,15})") + "$")

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


class Request:
    def __init__(self, app, tx, headers, body, query, user):
        self.app, self.tx, self.headers = app, tx, headers
        self.body, self.query, self.user = body, query, user


@route("GET", "/health", "open")
def health(request):
    return {"ok": True}


@route("POST", "/login/request", "open")
def login_request(request):
    address = validate.email(request.body.get("email"))
    request.app.auth.request_link(request.tx, address)
    return {}


@route("POST", "/login", "open")
def login(request):
    token = validate.text(request.body.get("token"), "token")
    return request.app.auth.log_in(request.tx, token)


@route("POST", "/logout")
def logout(request):
    request.app.auth.log_out(request.tx, request.headers)
    return {}


@route("POST", "/logout/all")
def logout_all(request):
    request.app.auth.log_out_everywhere(request.tx, request.user)
    return {}


@route("GET", "/members", "organiser")
def list_members(request):
    return {"members": members.listing(request.tx)}


@route("POST", "/members", "organiser")
def add_member(request):
    return 201, {"id": members.add(request.tx, request.user, request.body)}


@route("GET", "/members/me")
def my_details(request):
    return members.public(request.user)


@route("PATCH", "/members/me")
def change_my_details(request):
    members.change_own(request.tx, request.user, request.body)
    return {}


@route("PATCH", "/members/{id}", "organiser")
def change_member(request, member_id):
    members.change(request.tx, request.user, member_id, request.body)
    return {}


@route("DELETE", "/members/{id}", "organiser")
def switch_off_member(request, member_id):
    members.switch_off(request.tx, request.user, member_id)
    return {}


@route("POST", "/members/{id}/erase", "organiser")
def erase_member(request, member_id):
    members.erase(request.tx, request.user, member_id)
    return {}


@route("GET", "/trips")
def list_trips(request):
    past = request.query.get("past", ["false"])[0].lower() == "true"
    return {"trips": trips.listing(request.tx, request.user, past)}


@route("POST", "/trips", "organiser")
def create_trip(request):
    return 201, {"id": trips.create(request.tx, request.user, request.body)}


@route("GET", "/trips/{id}")
def show_trip(request, trip_id):
    return trips.detail(request.tx, request.user, trip_id)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(request, trip_id):
    trips.change(request.tx, request.user, trip_id, request.body)
    return {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(request, trip_id):
    trips.cancel(request.tx, request.user, trip_id)
    return {}


def _booking_target(request, trip_id):
    """The trip, and whose booking: the caller's, or (organisers only) `member_id`'s."""
    trip = trips.require(request.tx, trip_id)
    member_id = request.body.get("member_id")
    if member_id is None or member_id == request.user["id"]:
        return trip, request.user["id"]
    if not request.user["organiser"]:
        raise not_allowed("Only an organiser can do that for someone else.")
    member = members.require(request.tx, validate.integer(member_id, "member_id"))
    if not member["active"]:
        raise not_found("That member has been switched off.")
    return trip, member["id"]


@route("POST", "/trips/{id}/signup")
def sign_up(request, trip_id):
    trip, member_id = _booking_target(request, trip_id)
    guest = request.body.get("guest_name")
    if guest is not None:
        guest = validate.text(guest, "guest_name")
    return bookings.sign_up(request.tx, request.user, trip, member_id, guest)


@route("POST", "/trips/{id}/dropout")
def drop_out(request, trip_id):
    trip, member_id = _booking_target(request, trip_id)
    return bookings.drop_out(request.tx, request.user, trip, member_id)


@route("POST", "/trips/{id}/accept")
def accept(request, trip_id):
    trip, member_id = _booking_target(request, trip_id)
    return bookings.accept(request.tx, request.user, trip, member_id)


@route("DELETE", "/trips/{id}/guest")
def remove_guest(request, trip_id):
    trip, member_id = _booking_target(request, trip_id)
    return bookings.remove_guest(request.tx, request.user, trip, member_id)


@route("GET", "/log", "organiser")
def read_log(request):
    return {"log": transfer.log_entries(request.tx)}


@route("GET", "/mail/failures", "organiser")
def mail_failures(request):
    return {"failures": mail.failures(request.tx)}


@route("GET", "/export", "organiser")
def export(request):
    return transfer.export(request.tx)


def handle(app, method, target, headers, body):
    """Run one call in one transaction. Returns (status, reply)."""
    url = urlsplit(target)
    for wanted, pattern, who, handler in ROUTES:
        match = pattern.match(url.path)
        if wanted == method and match:
            break
    else:
        raise not_found()

    with unit_of_work(app) as tx:
        user = None
        if who != "open":
            user = app.auth.identify(tx, headers)
            if who == "organiser" and not user["organiser"]:
                raise not_allowed()
        request = Request(app, tx, headers, body, parse_qs(url.query), user)
        result = handler(request, *map(int, match.groups()))
        if method != "GET":
            reminders.send_due(tx)  # a late booking gets its reminder straight away

    # Waiting on a remote mail service for login links would show who is a member.
    if app.delivery.local or handler is not login_request:
        app.delivery.wait_for(tx.mail_ids)
    else:
        app.delivery.wake.set()
    return result if isinstance(result, tuple) else (200, result)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def do_any(self):
        try:
            status, reply = handle(self.server.app, self.command, self.path, self.headers,
                                   self._read_body())
        except Refused as refusal:
            status = refusal.status
            reply = {"error": refusal.code, "message": refusal.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status = 500
            reply = {"error": "server_error", "message": "Something went wrong. Please try again."}
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = do_any

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise invalid("The request is too large.")
            raw = self.rfile.read(length)
            body = json.loads(raw.decode("utf-8")) if raw.strip() else {}
        except (ValueError, RecursionError):
            raise invalid("The request body must be JSON.")
        if not isinstance(body, dict):
            raise invalid("The request body must be a JSON object.")
        return body

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many people booking a popular trip at once

    def __init__(self, port, app):
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
