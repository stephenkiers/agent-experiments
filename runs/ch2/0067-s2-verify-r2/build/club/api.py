"""JSON over HTTP: routing, who may call what, and starting the server."""
import json
import logging
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import bookings, config, members, timed, trips
from .clock import Clock
from .errors import Refused
from .store import Store

TICK_SECONDS = 0.25
MAX_BODY_BYTES = 64 * 1024
log = logging.getLogger("club")


# Each handler takes (tx, request) and returns (status, reply body).

def health(tx, request):
    return 200, {"ok": True}


def request_login(tx, request):
    members.request_login(tx, request.body)
    return 200, {"ok": True}


def log_in(tx, request):
    return 200, members.log_in(tx, request.body)


def list_members(tx, request):
    return 200, {"members": members.listing(tx)}


def add_member(tx, request):
    return 201, {"id": members.add(tx, request.body)}


def update_member(tx, request):
    members.update(tx, request.id, request.body)
    return 200, {"ok": True}


def remove_member(tx, request):
    members.remove(tx, request.id)
    return 200, {"ok": True}


def list_trips(tx, request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(tx, request.member, past)}


def create_trip(tx, request):
    return 201, {"id": trips.create(tx, request.member, request.body)}


def show_trip(tx, request):
    return 200, trips.detail(tx, request.id, request.member)


def update_trip(tx, request):
    trips.update(tx, request.id, request.body)
    return 200, {"ok": True}


def cancel_trip(tx, request):
    trips.cancel(tx, request.id)
    return 200, {"ok": True}


def sign_up(tx, request):
    return 200, bookings.sign_up(tx, request.member, request.id, request.body)


def accept(tx, request):
    return 200, bookings.accept(tx, request.member, request.id, request.body)


def drop_out(tx, request):
    bookings.drop_out(tx, request.member, request.id, request.body)
    return 200, {"ok": True}


ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ROUTES = [
    ("GET", r"/health", ANYONE, health),
    ("POST", r"/login/request", ANYONE, request_login),
    ("POST", r"/login", ANYONE, log_in),
    ("GET", r"/members", ORGANISER, list_members),
    ("POST", r"/members", ORGANISER, add_member),
    ("PATCH", r"/members/(\d+)", ORGANISER, update_member),
    ("DELETE", r"/members/(\d+)", ORGANISER, remove_member),
    ("GET", r"/trips", MEMBER, list_trips),
    ("POST", r"/trips", ORGANISER, create_trip),
    ("GET", r"/trips/(\d+)", MEMBER, show_trip),
    ("PATCH", r"/trips/(\d+)", ORGANISER, update_trip),
    ("POST", r"/trips/(\d+)/cancel", ORGANISER, cancel_trip),
    ("POST", r"/trips/(\d+)/signup", MEMBER, sign_up),
    ("POST", r"/trips/(\d+)/accept", MEMBER, accept),
    ("POST", r"/trips/(\d+)/dropout", MEMBER, drop_out),
]


class Request:
    def __init__(self, record_id, query, body):
        self.id = record_id
        self.query = query
        self.body = body
        self.member = None


def route(method, path):
    path_exists = False
    for route_method, pattern, who, handler in ROUTES:
        match = re.fullmatch(pattern, path)
        if match:
            path_exists = True
            if route_method == method:
                record_id = int(match[1][:20]) if match.groups() else None
                return who, handler, record_id
    if path_exists:
        raise Refused(405, "that method is not allowed here")
    raise Refused(404, "no such address")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # don't let a stalled connection hold a thread for ever

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "something went wrong on our side"}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _dispatch(self):
        url = urlsplit(self.path)
        body = self._read_body()
        who, handler, record_id = route(self.command, url.path)
        request = Request(record_id, parse_qs(url.query), body)
        store = self.server.store

        # Settle anything that has fallen due before the request changes things,
        # and again afterwards so a late booking gets its reminder at once.
        with store.transaction() as tx:
            timed.run_due(tx)
        with store.transaction() as tx:
            if who != ANYONE:
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                request.member = members.for_session(
                    tx, session.strip() if scheme.lower() == "bearer" else None)
                if who == ORGANISER and not request.member["organiser"]:
                    raise Refused(403, "only an organiser can do that")
            result = handler(tx, request)
        with store.transaction() as tx:
            timed.run_due(tx)
        try:
            store.deliver_mail()
        except OSError:
            log.exception("could not write mail; will retry")
        return result

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "bad Content-Length") from None
        if length < 0 or length > MAX_BODY_BYTES:
            raise Refused(413, "request body is too large")
        raw = self.rfile.read(length)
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
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """The base class's own refusals (e.g. unknown method), as JSON."""
        self.close_connection = True
        self._reply(405 if code == 501 else code, {"error": message or "bad request"})

    def log_message(self, format, *args):
        log.info(format, *args)


class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True

    def __init__(self, port, store):
        super().__init__(("127.0.0.1", port), Handler)
        self.store = store


def keep_time(store, stop):
    while not stop.is_set():
        try:
            with store.transaction() as tx:
                timed.run_due(tx)
            store.deliver_mail()
        except Exception:
            log.exception("timed work failed; will retry")
            time.sleep(1)
        stop.wait(TICK_SECONDS)


def open_store(environ):
    """The club's data, set up from the environment."""
    missing = [name for name in ("DATA_DIR", "ORGANISER_EMAIL") if not environ.get(name)]
    if missing:
        sys.exit(f"Please set {' and '.join(missing)} (see README.md).")
    data_dir = Path(environ["DATA_DIR"])
    data_dir.mkdir(parents=True, exist_ok=True)
    organiser = environ["ORGANISER_EMAIL"].strip()
    store = Store(data_dir, config.load(data_dir, organiser), Clock(data_dir))
    with store.transaction() as tx:
        members.ensure_first_organiser(tx, organiser)
    return store


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if not os.environ.get("PORT"):
        sys.exit("Please set PORT (see README.md).")
    store = open_store(os.environ)
    server = Server(int(os.environ["PORT"]), store)
    stop = threading.Event()
    threading.Thread(target=keep_time, args=(store, stop), daemon=True).start()
    log.info("listening on http://127.0.0.1:%s", server.server_address[1])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
