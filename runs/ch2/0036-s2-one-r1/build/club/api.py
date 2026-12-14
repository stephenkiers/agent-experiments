"""The HTTP layer: routes, who may call them, and starting the server."""

import json
import os
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, config, fields, members, store, timed, trips
from .errors import Refused

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.25

# Who may call a route.
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ROUTES = []


def route(method, path, who):
    """Register a handler. "{id}" in the path is passed to it as a number."""
    pattern = re.compile(path.replace("{id}", r"(\d{1,12})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler

    return register


class Request:
    def __init__(self, unit, caller, body, query):
        self.unit, self.caller, self.body, self.query = unit, caller, body, query


@route("GET", "/health", ANYONE)
def health(request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(request):
    auth.request_link(request.unit, fields.email(request.body))
    return 200, {}


@route("POST", "/login", ANYONE)
def login(request):
    return 200, auth.log_in(request.unit, fields.text(request.body, "token"))


@route("GET", "/members", ORGANISER)
def list_members(request):
    return 200, {"members": members.listing(request.unit)}


@route("POST", "/members", ORGANISER)
def add_member(request):
    return 201, {"id": members.add(request.unit, request.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def change_member(request, member_id):
    members.change(request.unit, member_id, request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(request, member_id):
    members.remove(request.unit, member_id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(request):
    include_past = request.query.get("include_past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(request.unit, request.caller, include_past)}


@route("POST", "/trips", ORGANISER)
def create_trip(request):
    return 201, {"id": trips.create(request.unit, request.caller, request.body)}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(request, trip_id):
    return 200, trips.detail(request.unit, trip_id, request.caller)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(request, trip_id):
    trips.change(request.unit, trip_id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(request, trip_id):
    trips.cancel(request.unit, trip_id)
    return 200, {}


def _booking_for(request):
    """Whose booking is meant: the caller's, or, for organisers, `member_id`'s."""
    member_id = request.body.get("member_id")
    if member_id is None or member_id == request.caller["id"]:
        return request.caller, False
    if not request.caller["organiser"]:
        raise Refused("Only organisers can act for another member.", 403)
    member = members.find(request.unit, fields.whole_number(member_id, "member_id"))
    if not member["active"]:
        raise Refused("That member has been removed from the club.")
    return member, True


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(request, trip_id):
    member, by_organiser = _booking_for(request)
    return 200, bookings.sign_up(request.unit, trip_id, member, request.body, by_organiser)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(request, trip_id):
    member, by_organiser = _booking_for(request)
    bookings.drop_out(request.unit, trip_id, member, by_organiser)
    return 200, {}


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(request, trip_id):
    member, _ = _booking_for(request)
    return 200, bookings.accept(request.unit, trip_id, member)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; a stalled connection is dropped
    store = None  # set by make_server

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "Something went wrong. Please try again."}
        self._reply(status, reply)

    def _dispatch(self):
        url = urlsplit(self.path)
        raw = self._read_body()  # read before any refusal, so the reply is not lost
        for method, pattern, who, handler in ROUTES:
            match = pattern.fullmatch(url.path)
            if match and method == self.command:
                break
        else:
            raise Refused("There is nothing here.", 404)
        body = self._parse(raw)
        with self.store.unit() as unit:
            timed.run_due(unit)  # anything already due happens before this request
        with self.store.unit() as unit:
            caller = None
            if who != ANYONE:
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                if scheme.lower() != "bearer":
                    raise Refused("Please log in.", 401)
                caller = auth.member_for_session(unit, session.strip())
            if who == ORGANISER and not caller["organiser"]:
                raise Refused("Only organisers can do that.", 403)
            request = Request(unit, caller, body, parse_qs(url.query))
            return handler(request, *map(int, match.groups()))

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused("Bad Content-Length.", 400) from None
        if not 0 <= length <= MAX_BODY:
            raise Refused("The request is too large.", 413)
        return self.rfile.read(length)

    @staticmethod
    def _parse(raw):
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused("The body must be JSON.", 400) from None
        if not isinstance(body, dict):
            raise Refused("The body must be a JSON object.", 400)
        return body

    def _reply(self, status, reply):
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many members may click at once when a trip opens


def _tick_forever(app_store):
    while True:
        try:
            with app_store.unit() as unit:
                timed.run_due(unit)
        except Exception:
            traceback.print_exc()
        time.sleep(TICK_SECONDS)


def open_store(environ):
    organiser = environ.get("ORGANISER_EMAIL", "").strip()
    if not fields.EMAIL.fullmatch(organiser):
        sys.exit("Set ORGANISER_EMAIL to the first organiser's email address.")
    data_dir = Path(environ.get("DATA_DIR") or "data")
    app_store = store.Store(data_dir, config.load(default_contact=organiser))
    with app_store.unit() as unit:
        members.ensure_organiser(unit, organiser)
    return app_store


def main():
    app_store = open_store(os.environ)
    handler = type("BoundHandler", (Handler,), {"store": app_store})
    server = Server(("127.0.0.1", int(os.environ.get("PORT") or 8000)), handler)
    threading.Thread(target=_tick_forever, args=(app_store,), daemon=True).start()
    print(f"Listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
