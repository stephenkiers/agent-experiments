"""HTTP: routing, permissions and JSON.  Also starts the server."""

import json
import logging
import os
import re
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, config, members, trips
from .errors import Refused
from .store import Store

LARGEST_BODY = 64 * 1024
TICK_SECONDS = 0.5  # how often timed work is looked for

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who=MEMBER):
    """Register a handler.  `{id}` in the pattern becomes an integer argument."""
    regex = re.compile(pattern.replace("{id}", r"(\d{1,15})"))

    def register(function):
        ROUTES.append((method, regex, who, function))
        return function
    return register


class Call:
    def __init__(self, work, member, body, query):
        self.work, self.member, self.body, self.query = work, member, body, query


@route("GET", "/health", ANYONE)
def health(call):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(call):
    auth.request_link(call.work, call.body)
    return 200, {"message": "If that address belongs to a member, a link has been sent"}


@route("POST", "/login", ANYONE)
def login(call):
    return 200, auth.log_in(call.work, call.body)


@route("GET", "/members", ORGANISER)
def list_members(call):
    return 200, {"members": members.listing(call.work)}


@route("POST", "/members", ORGANISER)
def add_member(call):
    return 201, {"id": members.add(call.work, call.body)}


@route("PATCH", "/members/{id}")
def update_member(call, member_id):
    members.update(call.work, call.member, member_id, call.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(call, member_id):
    members.remove(call.work, call.member, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(call):
    past = call.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(call.work, call.member, include_past=past)}


@route("POST", "/trips", ORGANISER)
def add_trip(call):
    return 201, {"id": trips.add(call.work, call.member, call.body)}


@route("GET", "/trips/{id}")
def show_trip(call, trip_id):
    return 200, trips.view(call.work, call.member, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(call, trip_id):
    trips.update(call.work, trip_id, call.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(call, trip_id):
    trips.cancel(call.work, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def signup(call, trip_id):
    return 200, bookings.signup(call.work, call.member, trip_id, call.body)


@route("POST", "/trips/{id}/accept")
def accept(call, trip_id):
    return 200, bookings.accept(call.work, call.member, trip_id, call.body)


@route("POST", "/trips/{id}/dropout")
def dropout(call, trip_id):
    bookings.dropout(call.work, call.member, trip_id, call.body)
    return 200, {}


def dispatch(store, method, target, authorization, raw_body):
    """Carry out one request and return (status, reply)."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    matches = [(m, match, who, handler) for m, regex, who, handler in ROUTES
               if (match := regex.fullmatch(path))]
    if not matches:
        raise Refused(404, "There is nothing at that address")
    for wanted, match, who, handler in matches:
        if wanted == method:
            break
    else:
        raise Refused(405, "That address does not accept this method")

    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        raise Refused(400, "The request body is not valid JSON")
    if not isinstance(body, dict):
        raise Refused(400, "The request body must be a JSON object")
    if who == ANYONE and method == "GET":
        return handler(Call(None, None, body, {}))  # health needs no database

    with store.work() as work:
        member = None
        if who != ANYONE:
            member = auth.member_for(work, authorization)
            if who == ORGANISER and not member["organiser"]:
                raise Refused(403, "Only an organiser can do that")
        call = Call(work, member, body, parse_qs(url.query))
        return handler(call, *map(int, match.groups()))


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall
    server_version = "ClubTrips"

    def _handle(self):
        try:
            length = self.headers.get("Content-Length") or "0"
            if not length.isdecimal():
                raise Refused(400, "Content-Length must be a number")
            length = int(length)
            if length > LARGEST_BODY:
                raise Refused(413, "The request body is too large")
            status, reply = dispatch(self.server.store, self.command, self.path,
                                     self.headers.get("Authorization"),
                                     self.rfile.read(length))
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Request failed")
            status, reply = 500, {"error": "Something went wrong on the server"}
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def server_bind(self):
        # HTTPServer also looks up the host's name, which can stall start-up.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def run_timed_work(store):
    while True:
        try:
            with store.work():
                pass  # every unit of work sends the reminders that are due
        except Exception:
            logging.exception("Timed work failed; will try again")
        time.sleep(TICK_SECONDS)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.umask(0o077)  # members' details are for this account only
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        raise SystemExit("Set PORT to a port number and DATA_DIR to a folder")

    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir, config.load(data_dir / "config.json"))
    with store.work() as work:
        members.ensure_organiser(work, os.environ.get("ORGANISER_EMAIL"))

    server = Server(("127.0.0.1", port), Handler)
    server.store = store
    threading.Thread(target=run_timed_work, args=(store,), daemon=True).start()
    logging.info("Listening on 127.0.0.1:%d, data in %s", port, data_dir)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
