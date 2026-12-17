"""The HTTP interface, start-up and the timer for timed work."""

import json
import logging
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import config as config_module
from . import members
from .clock import Clock
from .db import Database
from .errors import Refused
from .mail import Mailer
from .trips import Trips

log = logging.getLogger("club")

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5

# Who may call a route.
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who=MEMBER):
    def register(handler):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,18})")), who, handler))
        return handler
    return register


class Request:
    """What a route handler gets to work with."""

    def __init__(self, app, conn, body, query, now):
        self.app, self.conn, self.body, self.query, self.now = app, conn, body, query, now
        self.user = None

    def subject(self):
        """The member being acted for: yourself, or `member_id` if an organiser."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user
        if not self.user["organiser"]:
            raise Refused(403, "Only organisers can do that for someone else.")
        return members.find(self.conn, member_id)


@route("GET", "/health", ANYONE)
def health(req):
    return 200, {"status": "ok"}


@route("POST", "/login/request", ANYONE)
def login_request(req):
    members.request_login(req.conn, req.app.mailer, req.body, req.now)
    return 200, {"status": "If that address belongs to a member, a link is on its way."}


@route("POST", "/login", ANYONE)
def login(req):
    return 200, members.log_in(req.conn, req.body, req.now)


@route("GET", "/members", ORGANISER)
def list_members(req):
    rows = req.conn.execute("SELECT * FROM members WHERE active ORDER BY name, id")
    return 200, {"members": [members.public(r) for r in rows]}


@route("POST", "/members", ORGANISER)
def add_member(req):
    return 201, {"id": members.add(req.conn, req.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def change_member(req, member_id):
    members.update(req.conn, member_id, req.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(req, member_id):
    req.app.trips.remove_member(req.conn, member_id, req.user, req.now)
    return 200, {}


@route("GET", "/trips")
def list_trips(req):
    include_past = req.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": req.app.trips.listing(req.conn, req.user, req.now, include_past)}


@route("POST", "/trips", ORGANISER)
def create_trip(req):
    return 201, {"id": req.app.trips.create(req.conn, req.user, req.body, req.now)}


@route("GET", "/trips/{id}")
def get_trip(req, trip_id):
    return 200, req.app.trips.detail(req.conn, trip_id, req.user)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(req, trip_id):
    req.app.trips.change(req.conn, trip_id, req.body, req.now)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(req, trip_id):
    req.app.trips.cancel(req.conn, trip_id, req.now)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def signup(req, trip_id):
    return 200, req.app.trips.signup(
        req.conn, trip_id, req.subject(), req.user, req.body, req.now)


@route("POST", "/trips/{id}/dropout")
def dropout(req, trip_id):
    req.app.trips.dropout(req.conn, trip_id, req.subject(), req.user, req.now)
    return 200, {"status": "out"}


@route("POST", "/trips/{id}/accept")
def accept(req, trip_id):
    return 200, req.app.trips.accept(
        req.conn, trip_id, req.subject(), req.user, req.now)


class App:
    def __init__(self, data_dir, organiser_email=""):
        self.db = Database(data_dir)
        config = config_module.load(data_dir)
        self.clock = Clock(data_dir)
        self.mailer = Mailer(data_dir, config)
        self.trips = Trips(config, self.mailer, organiser_email.strip().lower())
        if organiser_email.strip():
            with self.db.transaction() as conn:
                members.ensure_first_organiser(conn, organiser_email)

    def handle(self, method, target, session, body):
        """Run one request as a single transaction. Returns (status, reply)."""
        url = urlsplit(target)
        matches = [(m, pattern.fullmatch(url.path), who, fn) for m, pattern, who, fn in ROUTES]
        matches = [entry for entry in matches if entry[1]]
        if not matches:
            raise Refused(404, "There is nothing at that address.")
        for route_method, match, who, handler in matches:
            if route_method == method:
                break
        else:
            raise Refused(405, "That address does not accept that method.")

        with self.db.transaction() as conn:
            req = Request(self, conn, body, parse_qs(url.query), self.clock.now())
            if who != ANYONE:
                req.user = members.from_session(conn, session, req.now)
                if who == ORGANISER and not req.user["organiser"]:
                    raise Refused(403, "Only organisers can do that.")
            # Catch up first, so the request sees an up-to-date state, and again
            # afterwards, so that (say) a late booking is reminded at once.
            self.trips.run_due(conn, req.now)
            reply = handler(req, *(int(g) for g in match.groups()))
            self.trips.run_due(conn, req.now)
        self.deliver()
        return reply

    def deliver(self):
        """Write queued mail. A failure is logged and retried on the next tick."""
        try:
            with self.db.transaction() as conn:
                self.mailer.flush(conn)
        except Exception:
            log.exception("Could not write mail; will try again")

    def tick(self):
        with self.db.transaction() as conn:
            self.trips.run_due(conn, self.clock.now())
        self.deliver()

    def run_timer(self, stop):
        while not stop.wait(TICK_SECONDS):
            try:
                self.tick()
            except Exception:
                log.exception("Timed work failed; will try again")


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _read_body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise Refused(400, "Bad Content-Length.")
            if not 0 <= length <= MAX_BODY:
                raise Refused(413, "That request is too large.")
            raw = self.rfile.read(length)
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw)
            except (ValueError, RecursionError):
                raise Refused(400, "The request body is not valid JSON.")
            if not isinstance(body, dict):
                raise Refused(400, "The request body must be a JSON object.")
            return body

        def _serve(self):
            try:
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                session = session.strip() if scheme.lower() == "bearer" else ""
                status, reply = app.handle(self.command, self.path, session, self._read_body())
            except Refused as refusal:
                status, reply = refusal.status, {"error": str(refusal)}
            except Exception:
                log.exception("Request failed")
                status, reply = 500, {"error": "Something went wrong."}
            payload = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    return Handler


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    data_dir = os.environ.get("DATA_DIR", "data")
    organiser = os.environ.get("ORGANISER_EMAIL", "")
    if not organiser:
        log.warning("ORGANISER_EMAIL is not set")
    app = App(data_dir, organiser)
    server = ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8000"))), make_handler(app))
    stop = threading.Event()
    threading.Thread(target=app.run_timer, args=(stop,), daemon=True).start()
    log.info("Listening on http://127.0.0.1:%s", server.server_address[1])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        app.db.close()
