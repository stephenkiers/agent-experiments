"""HTTP and JSON. `handle` does all the routing and is usable without a socket."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, stats, transfer, trips
from .clock import iso
from .errors import Refused, SetupError

MAX_BODY = 1_000_000
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who, status=200):
    def register(function):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,15})") + r"/?\Z")
        ROUTES.append((method, regex, who, status, function))
        return function
    return register


# Each handler gets a Call and any ids from the path, and returns the reply body.
class Call:
    def __init__(self, app, now, actor, body, query):
        self.app, self.now, self.actor, self.body, self.query = app, now, actor, body, query


@route("GET", "/health", ANYONE)
def health(call):
    return {"status": "ok"}


@route("POST", "/login/request", ANYONE)
def login_request(call):
    return call.app.auth.request_link(call.app, call.now, call.body)


@route("POST", "/login", ANYONE)
def login(call):
    return call.app.auth.login(call.app, call.now, call.body)


@route("POST", "/members", ORGANISER, status=201)
def add_member(call):
    return members.add(call.app, call.now, call.actor, call.body)


@route("PATCH", "/members/{id}", ORGANISER)
def change_member(call, member_id):
    members.change(call.app, call.now, call.actor, member_id, call.body)
    return {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(call, member_id):
    members.remove(call.app, call.now, call.actor, member_id)
    return {}


@route("POST", "/trips", ORGANISER, status=201)
def create_trip(call):
    return trips.create(call.app, call.now, call.actor, call.body)


@route("GET", "/trips", MEMBER)
def list_trips(call):
    past = call.query.get("include_past") or call.query.get("past") or [""]
    return trips.listing(call.app, call.now, call.actor, past[0].lower() in ("1", "true", "yes"))


@route("GET", "/me/trips", MEMBER)
def my_trips(call):
    return trips.mine(call.app, call.now, call.actor)


@route("GET", "/trips/{id}", MEMBER)
def show_trip(call, trip_id):
    return trips.detail(call.app, call.actor, trips.get(call.app, trip_id))


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(call, trip_id):
    trips.change(call.app, call.now, call.actor, trips.get(call.app, trip_id), call.body)
    return {}


@route("POST", "/trips/{id}/copy", ORGANISER, status=201)
def copy_trip(call, trip_id):
    return trips.copy(call.app, call.now, call.actor, trips.get(call.app, trip_id), call.body)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(call, trip_id):
    trips.cancel(call.app, call.now, call.actor, trips.get(call.app, trip_id))
    return {}


@route("POST", "/trips/{id}/reopen", ORGANISER)
def reopen_trip(call, trip_id):
    trips.reopen(call.app, call.now, call.actor, trips.get(call.app, trip_id))
    return {}


def _booking_route(path, action):
    def handler(call, trip_id):
        trip = trips.get(call.app, trip_id)
        return action(call.app, call.now, call.actor, trip, call.body)
    route("POST", "/trips/{id}/" + path, MEMBER)(handler)


_booking_route("signup", bookings.signup)
_booking_route("dropout", bookings.dropout)
_booking_route("accept", bookings.accept)


@route("GET", "/export", ORGANISER)
def export(call):
    return transfer.export(call.app)


@route("GET", "/stats", ORGANISER)
def club_stats(call):
    return stats.summary(call.app, call.now)


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(call):
    rows = call.app.store.all("SELECT * FROM mail WHERE error IS NOT NULL ORDER BY id")
    return {"failures": [
        {"id": r["id"], "at": iso(r["at"], call.app.config.zone), "to": r["recipient"],
         "subject": r["subject"], "body": r["body"], "kind": r["kind"], "error": r["error"]}
        for r in rows
    ]}


@route("GET", "/log", ORGANISER)
def read_log(call):
    rows = call.app.store.all("SELECT * FROM log ORDER BY id")
    return {"log": [
        {"at": iso(r["at"], call.app.config.zone), "by": r["by"], "action": r["action"],
         "member": r["member"], "trip_id": r["trip_id"]}
        for r in rows
    ]}


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise Refused(400, "Sorry, that request could not be understood.")
    return body


def handle(app, method, target, headers, raw_body=b""):
    """Answer one request. `headers` has lower-case names. Returns (status, body)."""
    try:
        parts = urlsplit(target)
        for route_method, regex, who, status, function in ROUTES:
            match = regex.match(parts.path)
            if route_method != method or not match:
                continue
            if function is health:
                return 200, function(None)

            def work(now):
                actor = None
                if who != ANYONE:
                    actor = app.auth.caller(app, now, headers)
                if who == ORGANISER and not actor["organiser"]:
                    raise Refused(403, "Sorry, only an organiser can do that.")
                call = Call(app, now, actor, _parse_body(raw_body), parse_qs(parts.query))
                return function(call, *map(int, match.groups()))

            return status, app.perform(work)
        raise Refused(404, "Sorry, there is nothing at that address.")
    except Refused as refusal:
        return refusal.status, {"message": refusal.message}
    except Exception:
        logging.exception("Request failed: %s %s", method, target)
        return 500, {"message": "Sorry, something went wrong on our side."}


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _respond(self):
        length = self.headers.get("content-length") or "0"
        if not length.isdigit() or int(length) > MAX_BODY:
            return self._reply(413, {"message": "Sorry, that request is too large."})
        raw = self.rfile.read(int(length))
        headers = {name.lower(): value for name, value in self.headers.items()}
        self._reply(*handle(self.server.app, self.command, self.path, headers, raw))

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _respond

    def _reply(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Refusals made by the standard library are JSON too."""
        self._reply(code, {"message": "Sorry, that request could not be understood."})

    def log_message(self, format, *args):
        pass  # request lines are not worth keeping and may hold personal details


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def serve(app, port):
    try:
        server = Server(("127.0.0.1", int(port)), Handler)
    except (OSError, ValueError, OverflowError) as error:
        raise SetupError(f"Port {port!r} cannot be used ({error}).")
    server.app = app
    app.start_background_work()
    print(f"Listening on http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
