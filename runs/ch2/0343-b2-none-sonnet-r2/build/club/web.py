"""HTTP: routing, JSON, who may call what, and server start-up."""

import json
import logging
import os
import re
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth, members, trips, validate
from .errors import Refused
from .store import Store

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"


class Request:
    """What a handler for a logged-in caller is given."""

    def __init__(self, db, now, member, session, body, item_id):
        self.db, self.now, self.member = db, now, member
        self.session, self.body, self.id = session, body, item_id


# (method, path, who, success status, handler). Public handlers get (store, body).
ROUTES = [
    ("GET", r"/health", PUBLIC, 200, lambda store, body: {"ok": True}),
    ("POST", r"/login/request", PUBLIC, 200, auth.request_link),
    ("POST", r"/login", PUBLIC, 200, auth.log_in),
    ("POST", r"/logout", MEMBER, 200,
     lambda r: auth.log_out(r.db, r.session) or {}),
    ("GET", r"/members", ORGANISER, 200, lambda r: members.list_all(r.db)),
    ("POST", r"/members", ORGANISER, 201, lambda r: members.add(r.db, r.body)),
    ("DELETE", r"/members/(\d+)", ORGANISER, 200,
     lambda r: members.remove(r.db, r.now, r.id)),
    ("GET", r"/trips", MEMBER, 200, lambda r: trips.list_all(r.db, r.member)),
    ("POST", r"/trips", ORGANISER, 201, lambda r: trips.create(r.db, r.now, r.body)),
    ("GET", r"/trips/(\d+)", MEMBER, 200,
     lambda r: trips.show(r.db, r.member, r.id)),
    ("PATCH", r"/trips/(\d+)", ORGANISER, 200,
     lambda r: trips.change(r.db, r.now, r.member, r.id, r.body)),
    ("POST", r"/trips/(\d+)/cancel", ORGANISER, 200,
     lambda r: trips.cancel(r.db, r.now, r.member, r.id)),
    ("POST", r"/trips/(\d+)/signup", MEMBER, 200,
     lambda r: trips.sign_up(r.db, r.now, r.member, r.id)),
    ("POST", r"/trips/(\d+)/dropout", MEMBER, 200,
     lambda r: trips.drop_out(r.db, r.now, r.member, r.id)),
]


def _match(method, path):
    path_exists = False
    for route_method, pattern, who, status, handler in ROUTES:
        found = re.fullmatch(pattern, path, re.ASCII)
        if not found:
            continue
        path_exists = True
        if route_method == method:
            item_id = int(found[1]) if found.groups() else None
            if item_id is not None and item_id >= 2**63:
                break
            return who, status, handler, item_id
    if path_exists:
        raise Refused(405, "that method is not allowed here")
    raise Refused(404, "not found")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _handle(self):
        try:
            raw = self._read_body()
            who, status, handler, item_id = _match(
                self.command, self.path.split("?", 1)[0]
            )
            reply = self._call(who, handler, item_id, raw)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "something went wrong on our side"}
        self._send(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _call(self, who, handler, item_id, raw):
        store = self.server.store
        if who == PUBLIC:
            return handler(store, _json_object(raw))
        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        session = session.strip() if scheme.lower() == "bearer" else ""
        with store.transaction() as (db, now):
            member = auth.authenticate(db, now, session)
            if who == ORGANISER and not member["organiser"]:
                raise Refused(403, "only an organiser can do that")
            body = _json_object(raw)
            return handler(Request(db, now, member, session, body, item_id))

    def _read_body(self):
        length = self.headers.get("Content-Length", "0").strip()
        if not re.fullmatch(r"\d+", length, re.ASCII):
            raise Refused(400, "bad Content-Length")
        if int(length) > MAX_BODY:
            raise Refused(413, "request body is too large")
        return self.rfile.read(int(length))

    def _send(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        # Errors raised by the standard library are JSON too.
        self._send(code, {"error": message or "bad request"})

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)


def _json_object(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "the body is not valid JSON")
    if not isinstance(body, dict):
        raise Refused(400, "the body must be a JSON object")
    return body


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port, store):
        self.store = store
        super().__init__(("127.0.0.1", port), Handler)


def run_timed_work(store, stop):
    """Send reminders as they fall due, and retry any mail not yet written."""
    while not stop.is_set():
        try:
            with store.transaction() as (db, now):
                trips.send_due_reminders(db, now)
            store.flush_mail()
        except Exception:
            logging.exception("timed work failed; will try again")
        stop.wait(TICK_SECONDS)


def _setting(name):
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Set the {name} environment variable.")
    return value


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    port, data_dir = _setting("PORT"), _setting("DATA_DIR")
    try:
        address = validate.email({"email": _setting("ORGANISER_EMAIL")})
    except Refused:
        sys.exit("ORGANISER_EMAIL is not an email address.")

    store = Store(data_dir)
    with store.transaction() as (db, _):
        members.ensure_organiser(db, address)
    server = Server(int(port), store)

    stop = threading.Event()
    timer = threading.Thread(target=run_timed_work, args=(store, stop), daemon=True)
    timer.start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        timer.join(5)
        server.server_close()
        store.close()
