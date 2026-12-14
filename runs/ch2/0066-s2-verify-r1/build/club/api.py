"""The HTTP side: routes, who may call them, and starting the server."""

import json
import logging
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, config, members, timers, trips
from .db import Database
from .errors import Refused

TICK_SECONDS = 0.5
MAX_BODY = 64 * 1024
ROUTES = []  # (method, path pattern, who may call, handler)


def route(method, path, who="member"):
    """`who` is 'anyone', 'member' (logged in) or 'organiser'."""
    pattern = re.compile(path.replace("{id}", r"([0-9]{1,15})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


# Handlers take (ctx, user, data, *ids) and return (status, reply).

@route("GET", "/health", who="anyone")
def health(ctx, user, data):
    return 200, {"ok": True}


@route("POST", "/login/request", who="anyone")
def login_request(ctx, user, data):
    members.request_login(ctx, data)
    return 200, {}


@route("POST", "/login", who="anyone")
def login(ctx, user, data):
    return 200, members.log_in(ctx, data)


@route("GET", "/members", who="organiser")
def list_members(ctx, user, data):
    return 200, {"members": members.listing(ctx)}


@route("POST", "/members", who="organiser")
def add_member(ctx, user, data):
    return 201, {"id": members.add(ctx, data)}


@route("PATCH", "/members/{id}", who="organiser")
def change_member(ctx, user, data, member_id):
    members.update(ctx, member_id, data)
    return 200, {}


@route("DELETE", "/members/{id}", who="organiser")
def remove_member(ctx, user, data, member_id):
    members.remove(ctx, user, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(ctx, user, data):
    include_past = data.get("include_past") in ("1", "true")
    return 200, {"trips": trips.listing(ctx, user, include_past)}


@route("POST", "/trips", who="organiser")
def add_trip(ctx, user, data):
    return 201, {"id": trips.create(ctx, user, data)}


@route("GET", "/trips/{id}")
def show_trip(ctx, user, data, trip_id):
    return 200, trips.view(ctx, trip_id, user)


@route("PATCH", "/trips/{id}", who="organiser")
def change_trip(ctx, user, data, trip_id):
    trips.change(ctx, trip_id, data)
    return 200, {}


@route("POST", "/trips/{id}/cancel", who="organiser")
def cancel_trip(ctx, user, data, trip_id):
    trips.cancel(ctx, trip_id)
    return 200, {}


def _subject(ctx, user, data):
    """Whose booking is this? An organiser may act for someone with `member_id`."""
    member_id = data.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == user["id"]):
        return user, False
    if not user["organiser"]:
        raise Refused(403, "Only organisers can do this for someone else")
    return members.get_active(ctx, member_id), True


@route("POST", "/trips/{id}/signup")
def signup(ctx, user, data, trip_id):
    member, by_organiser = _subject(ctx, user, data)
    return 200, bookings.sign_up(ctx, trips.get(ctx, trip_id), member, data, by_organiser)


@route("POST", "/trips/{id}/accept")
def accept(ctx, user, data, trip_id):
    member, by_organiser = _subject(ctx, user, data)
    return 200, bookings.accept(ctx, trips.get(ctx, trip_id), member, by_organiser)


@route("POST", "/trips/{id}/dropout")
def dropout(ctx, user, data, trip_id):
    member, by_organiser = _subject(ctx, user, data)
    bookings.drop_out(ctx, trips.get(ctx, trip_id), member, by_organiser)
    return 200, {}


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # don't let a stalled connection hold a thread for ever
    database = None  # set by make_server

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_DELETE = do_PUT = do_GET

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Failed: %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong on the server"}
        payload = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length") from None
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "Request too large")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not valid JSON") from None
        if not isinstance(data, dict):
            raise Refused(400, "The request body must be a JSON object")
        return data

    def _dispatch(self):
        url = urlsplit(self.path)
        data = self._body()
        if self.command == "GET":
            data = {key: values[-1] for key, values in parse_qs(url.query).items()}
        path_known = False
        for method, pattern, who, handler in ROUTES:
            match = pattern.fullmatch(url.path)
            if not match:
                continue
            path_known = True
            if method != self.command:
                continue
            ids = [int(group) for group in match.groups()]
            with self.database.transaction() as ctx:
                user = None
                if who != "anyone":
                    scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
                    user = members.for_session(ctx, session.strip() if scheme == "Bearer" else "")
                    if who == "organiser" and not user["organiser"]:
                        raise Refused(403, "Only organisers can do this")
                return handler(ctx, user, data, *ids)
        if path_known:
            raise Refused(405, "Method not allowed")
        raise Refused(404, "Not found")

    def log_message(self, format, *args):
        pass  # request lines can carry personal data; errors are logged above


def run_timers(database):
    while True:
        try:
            with database.transaction() as ctx:
                timers.run_due(ctx)
        except Exception:
            logging.exception("Timed work failed; will try again")
        time.sleep(TICK_SECONDS)


def open_database():
    """Open DATA_DIR as set in the environment, creating the first organiser."""
    data_dir = os.environ.get("DATA_DIR")
    organiser = os.environ.get("ORGANISER_EMAIL")
    if not data_dir or not organiser:
        raise SystemExit("Set DATA_DIR and ORGANISER_EMAIL (see README.md)")
    os.makedirs(data_dir, exist_ok=True)
    database = Database(data_dir, config.load(data_dir, organiser.strip().lower()))
    with database.transaction() as ctx:
        members.ensure_first_organiser(ctx, organiser)
    return database


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
    port = os.environ.get("PORT", "")
    if not port.isdigit():
        raise SystemExit("Set PORT to the port to listen on")
    Handler.database = open_database()
    server = ThreadingHTTPServer(("127.0.0.1", int(port)), Handler)
    threading.Thread(target=run_timers, args=(Handler.database,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
