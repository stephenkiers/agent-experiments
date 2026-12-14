"""The HTTP side: routes, who may call them, JSON in and out."""
import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, mail, members, records, trips, validate
from .db import log
from .errors import Refused

LARGEST_BODY = 64 * 1024
ROUTES = []  # (method, pattern, who, handler)


def route(method, path, who="member"):
    """who: "anyone" (not logged in), "member" or "organiser"."""
    def register(handler):
        pattern = re.compile(path.replace("{id}", r"(\d{1,15})") + "$")
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


class Call:
    def __init__(self, tx, auth, user, body, query, headers):
        self.tx, self.auth, self.user = tx, auth, user
        self.body, self.query, self.headers = body, query, headers

    def target(self):
        """The member a sign-up is about: yourself, or (organisers only) `member_id`."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user["id"]
        if not self.user["organiser"]:
            raise Refused("Only an organiser can do this for someone else.", 403)
        return members.get(self.tx, validate.number(member_id, "member_id"))["id"]


@route("GET", "/health", "anyone")
def health(call):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def request_link(call):
    call.auth.request_link(call.tx, call.body)
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", "anyone")
def log_in(call):
    return 200, call.auth.log_in(call.tx, call.body)


@route("POST", "/logout")
def log_out(call):
    call.auth.log_out(call.tx, call.headers)
    return 200, {}


@route("POST", "/logout/all")
def log_out_everywhere(call):
    members.end_logins(call.tx, call.user["id"])
    return 200, {}


@route("GET", "/me")
def me(call):
    return 200, members.public(call.user)


@route("GET", "/members", "organiser")
def list_members(call):
    include_removed = call.query.get("removed") == "true"
    rows = call.tx.all("SELECT * FROM members WHERE active OR ? ORDER BY name, id",
                       include_removed)
    return 200, {"members": [members.public(r) for r in rows]}


@route("POST", "/members", "organiser")
def add_member(call):
    return 201, {"id": members.add(call.tx, call.body, call.user["id"])}


@route("PATCH", "/members/{id}", "organiser")
def change_member(call, member_id):
    members.change(call.tx, member_id, call.body, call.user["id"])
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(call, member_id):
    members.deactivate(call.tx, member_id, call.user["id"])
    return 200, {}


@route("POST", "/members/{id}/logout", "organiser")
def log_out_member(call, member_id):
    members.get(call.tx, member_id)
    members.end_logins(call.tx, member_id)
    log(call.tx, call.user["id"], "member_logged_out", member_id=member_id)
    return 200, {}


@route("POST", "/trips", "organiser")
def create_trip(call):
    return 201, {"id": trips.create(call.tx, call.body, call.user["id"])}


@route("GET", "/trips")
def list_trips(call):
    include_past = call.query.get("past") == "true"
    return 200, {"trips": trips.listing(call.tx, call.user, include_past)}


@route("GET", "/trips/{id}")
def show_trip(call, trip_id):
    return 200, trips.detail(call.tx, trip_id, call.user)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(call, trip_id):
    trips.change(call.tx, trip_id, call.body, call.user["id"])
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(call, trip_id):
    trips.cancel(call.tx, trip_id, call.user["id"])
    return 200, {}


@route("POST", "/trips/{id}/signup")
def sign_up(call, trip_id):
    guests = validate.guests(call.body, call.tx.config.max_guests)
    return 200, bookings.sign_up(call.tx, trips.get(call.tx, trip_id), call.target(), guests,
                                 call.user["id"])


@route("POST", "/trips/{id}/dropout")
def drop_out(call, trip_id):
    bookings.drop_out(call.tx, trips.get(call.tx, trip_id), call.target(), call.user["id"])
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(call, trip_id):
    return 200, bookings.accept(call.tx, trips.get(call.tx, trip_id), call.target(),
                                call.user["id"])


@route("GET", "/log", "organiser")
def read_log(call):
    wanted = {}
    for name in ("trip_id", "member_id"):
        if name in call.query:
            if not call.query[name].isdecimal():
                raise validate.bad(f"{name} must be a number.")
            wanted[name] = int(call.query[name])
    return 200, {"log": records.read_log(call.tx, **wanted)}


@route("GET", "/mail/failures", "organiser")
def mail_failures(call):
    return 200, {"failures": mail.failures(call.tx)}


@route("GET", "/export", "organiser")
def export(call):
    return 200, records.export(call.tx)


def handle(app, auth, method, target, headers, raw_body):
    url = urlsplit(target)
    matches = [(m, pattern.match(url.path), who, handler)
               for m, pattern, who, handler in ROUTES if pattern.match(url.path)]
    if not matches:
        raise Refused("There is nothing at that address.", 404)
    found = next((x for x in matches if x[0] == method), None)
    if found is None:
        raise Refused("That cannot be done here.", 405)
    _, match, who, handler = found
    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        raise validate.bad("The request body is not valid JSON.")
    if not isinstance(body, dict):
        raise validate.bad("The request body must be a JSON object.")
    query = {k: v[-1] for k, v in parse_qs(url.query).items()}
    ids = [int(i) for i in match.groups()]

    if handler is health:
        return health(None)
    with app.transaction() as tx:
        user = None if who == "anyone" else auth.identify(tx, headers)
        if who == "organiser" and not user["organiser"]:
            raise Refused("Only organisers can do that.", 403)
        if method != "GET":
            bookings.settle(tx)  # anything already due happens before this change
        result = handler(Call(tx, auth, user, body, query, headers), *ids)
        if method != "GET":
            bookings.settle(tx)  # and its consequences happen with it
        return result


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 256  # everyone may rush for a trip at once

    def __init__(self, address, app, auth, worker):
        self.app, self.auth, self.worker = app, auth, worker
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _serve(self):
        try:
            declared = self.headers.get("Content-Length") or "0"
            length = int(declared) if declared.isdecimal() else -1
            if not 0 <= length <= LARGEST_BODY:
                raise Refused("The request is too large.", 413)
            status, reply = handle(self.server.app, self.server.auth, self.command, self.path,
                                   self.headers, self.rfile.read(length))
            if self.command != "GET":
                self.server.worker.flush()
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
        except Exception:
            traceback.print_exc(file=sys.stderr)
            status, reply = 500, {"error": "Something went wrong. Please try again."}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def log_message(self, *args):
        pass  # errors are printed above; ordinary requests are not logged
