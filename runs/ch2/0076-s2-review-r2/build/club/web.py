"""HTTP: routing, reading requests, writing replies, and starting the server."""
import json
import logging
import os
import re
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

from . import audit, auth, config, members, reminders, signups, trips
from .backup import DailyBackup
from .clock import Clock
from .errors import Refused
from .store import Store

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.25  # how often we look for timed work

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ID = r"(\d{1,15})"

# (method, path, who may call it, function). Functions for ANYONE are called as
# f(tx, body); the rest as f(tx, user, body, *ids_from_the_path). For GET, the
# "body" is the query string, e.g. {"past": "true"}.
ROUTES = [
    ("POST", "/login/request", ANYONE, auth.request_login),
    ("POST", "/login", ANYONE, auth.login),
    ("POST", "/logout/all", MEMBER, auth.logout_everywhere),
    ("GET", "/me", MEMBER, members.me),
    ("PATCH", "/me", MEMBER, members.update_me),
    ("GET", "/members", ORGANISER, members.list_members),
    ("POST", "/members", ORGANISER, members.add_member),
    ("PATCH", f"/members/{ID}", MEMBER, members.update_member),  # checks who
    ("DELETE", f"/members/{ID}", ORGANISER, members.remove_member),
    ("POST", f"/members/{ID}/logout", ORGANISER, auth.sign_out_member),
    ("GET", "/trips", MEMBER, trips.list_trips),
    ("POST", "/trips", ORGANISER, trips.create_trip),
    ("GET", f"/trips/{ID}", MEMBER, trips.get_trip),
    ("PATCH", f"/trips/{ID}", ORGANISER, trips.change_trip),
    ("POST", f"/trips/{ID}/cancel", ORGANISER, trips.cancel_trip),
    ("POST", f"/trips/{ID}/signup", MEMBER, signups.sign_up),
    ("POST", f"/trips/{ID}/dropout", MEMBER, signups.drop_out),
    ("POST", f"/trips/{ID}/accept", MEMBER, signups.accept),
    ("POST", f"/trips/{ID}/signups", ORGANISER, signups.add_member_to_trip),
    ("DELETE", f"/trips/{ID}/signups/{ID}", ORGANISER, signups.remove_member_from_trip),
    ("GET", "/audit", ORGANISER, audit.entries),
]


def dispatch(store, method, target, session, raw_body):
    """Carry out one request and return (status, reply)."""
    path, _, query = target.partition("?")
    if (method, path) == ("GET", "/health"):
        return 200, {"ok": True}
    body = dict(parse_qsl(query)) if method == "GET" else _parse_body(raw_body)
    if (method, path) == ("POST", "/logout"):
        with store.transaction() as tx:
            return auth.logout(tx, session)

    path_exists = False
    for route_method, pattern, who, function in ROUTES:
        match = re.fullmatch(pattern, path)
        if not match:
            continue
        path_exists = True
        if route_method != method:
            continue
        with store.transaction() as tx:
            if who == ANYONE:
                return function(tx, body)
            user = auth.member_for_session(tx, session)
            if who == ORGANISER and not user["organiser"]:
                raise Refused(403, "only organisers can do that")
            return function(tx, user, body, *map(int, match.groups()))
    if path_exists:
        raise Refused(405, "that method is not allowed here")
    raise Refused(404, "no such address")


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "the body is not valid JSON") from None
    if not isinstance(body, dict):
        raise Refused(400, "the body must be a JSON object")
    return body


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # do not let a stalled client hold a thread for ever

    def handle_request(self):
        try:
            raw = self._read_body()
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            if scheme.lower() != "bearer":
                session = ""
            status, reply = dispatch(self.server.store, self.command, self.path,
                                     session.strip(), raw)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("failed: %s %s", self.command, self.path.partition("?")[0])
            status, reply = 500, {"error": "something went wrong on the server"}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_request

    def _read_body(self):
        if self.headers.get("Transfer-Encoding"):
            raise Refused(411, "send a Content-Length")
        length = self.headers.get("Content-Length", "0").strip()
        if not re.fullmatch(r"\d+", length):
            raise Refused(400, "bad Content-Length")
        if int(length) > MAX_BODY:
            raise Refused(413, "the body is too large")
        return self.rfile.read(int(length))

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors found by the standard library are JSON too."""
        self._reply(code, {"error": message or "bad request"})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many people sign up the moment a trip opens

    def __init__(self, address, store):
        super().__init__(address, Handler)
        self.store = store


def run_timed_work(store, stop):
    """Reminders, the daily backup, and any mail that could not be written."""
    backup = DailyBackup(store)
    while not stop.is_set():
        try:
            with store.transaction() as tx:
                reminders.send_due(tx)
        except Exception:
            logging.exception("timed work failed; will try again")
        backup.run_if_due()
        stop.wait(TICK_SECONDS)


def open_store(data_dir, organiser_email):
    """Read the settings, open (and if need be upgrade) the database."""
    os.makedirs(data_dir, exist_ok=True)
    store = Store(data_dir, Clock(data_dir), config.load(data_dir))
    try:
        with store.transaction() as tx:
            members.ensure_organiser(tx, organiser_email)
    except Refused:
        raise ValueError("ORGANISER_EMAIL is not an email address") from None
    return store


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(name)]
    if missing:
        sys.exit(f"Please set: {', '.join(missing)}")
    os.umask(0o077)  # members' details and login links are private
    try:
        store = open_store(os.environ["DATA_DIR"], os.environ["ORGANISER_EMAIL"])
    except ValueError as error:
        sys.exit(str(error))

    server = Server(("127.0.0.1", int(os.environ["PORT"])), store)
    threading.Thread(target=run_timed_work, args=(store, threading.Event()), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("listening on http://127.0.0.1:%s", os.environ["PORT"])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
