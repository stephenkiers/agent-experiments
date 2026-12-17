"""HTTP: routing, identifying the caller, and JSON in and out.

All requests (and the background worker) run one at a time under a single
lock, each inside one database transaction. That is plenty for a club of a
few hundred, and it means that when several people rush for the last place,
exactly one gets it and the rest go on the waiting list in the order they came.
"""

import json
import logging
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .db import Transaction
from .service import ApiError, bad_input, not_allowed, not_found
from .transfer import export_all
from .mailer import failure_rows, failure_view

log = logging.getLogger("club.http")

MAX_BODY = 1_000_000

# (method, path pattern, handler name, who may call it: None, "member" or "organiser")
ROUTES = [
    ("GET", r"/health", "health", None),
    ("POST", r"/login/request", "login_request", None),
    ("POST", r"/login", "login", None),
    ("POST", r"/logout", "logout", "member"),
    ("POST", r"/logout/all", "logout_all", "member"),
    ("GET", r"/members", "members_list", "organiser"),
    ("POST", r"/members", "members_add", "organiser"),
    ("GET", r"/members/me", "members_me", "member"),
    ("PATCH", r"/members/me", "members_update_me", "member"),
    ("PATCH", r"/members/(\d+)", "members_update", "organiser"),
    ("DELETE", r"/members/(\d+)", "members_switch_off", "organiser"),
    ("POST", r"/members/(\d+)/erase", "members_erase", "organiser"),
    ("GET", r"/trips", "trips_list", "member"),
    ("POST", r"/trips", "trips_create", "organiser"),
    ("GET", r"/trips/(\d+)", "trips_get", "member"),
    ("PATCH", r"/trips/(\d+)", "trips_update", "organiser"),
    ("POST", r"/trips/(\d+)/cancel", "trips_cancel", "organiser"),
    ("POST", r"/trips/(\d+)/signup", "trips_signup", "member"),
    ("POST", r"/trips/(\d+)/dropout", "trips_dropout", "member"),
    ("POST", r"/trips/(\d+)/accept", "trips_accept", "member"),
    ("DELETE", r"/trips/(\d+)/guest", "trips_remove_guest", "member"),
    ("GET", r"/log", "read_log", "organiser"),
    ("GET", r"/mail/failures", "mail_failures", "organiser"),
    ("GET", r"/export", "export", "organiser"),
]
ROUTES = [(method, re.compile(pattern + r"/?$"), name, who) for method, pattern, name, who in ROUTES]


class App:
    """Ties a request to the right Club method."""

    def __init__(self, club, mailer, lock):
        self.club = club
        self.mailer = mailer
        self.lock = lock

    def handle(self, method, raw_path, headers, raw_body):
        """Returns (status, reply dict)."""
        parsed = urllib.parse.urlsplit(raw_path)
        query = dict(urllib.parse.parse_qsl(parsed.query))
        path = parsed.path
        path_known = False
        for route_method, pattern, name, who in ROUTES:
            match = pattern.match(path)
            if not match:
                continue
            path_known = True
            if route_method != method:
                continue
            body = self._body(raw_body)
            with self.lock:
                with Transaction(self.club.db):
                    caller, session = self._caller(headers, who)
                    args = [int(g) for g in match.groups()]
                    status, reply = getattr(self, name)(caller, session, body, query, *args)
                # Send any mail this caused, now that the change is safely stored.
                # A sending problem must not turn a stored change into an error.
                try:
                    self.mailer.deliver_pending(self.club.db)
                except Exception:
                    log.exception("Sending mail failed; the worker will retry")
            return status, reply
        if path_known:
            raise ApiError(405, "not_allowed", f"{method} is not allowed here.")
        raise not_found("There is nothing at this address.")

    def _body(self, raw):
        if not raw or not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except ValueError:
            raise bad_input("The request body is not valid JSON.")
        if not isinstance(body, dict):
            raise bad_input("The request body must be a JSON object.")
        return body

    def _caller(self, headers, who):
        if who is None:
            return None, None
        club = self.club
        session = None
        if club.settings.auth == "header":
            email = headers.get("X-Member-Email", "")
            caller = club.member_for_email(email) if email.strip() else None
        else:
            auth = headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                session = auth[len("Bearer "):].strip()
            caller = club.member_for_session(session) if session else None
        if caller is None:
            raise ApiError(401, "not_logged_in", "Please log in.")
        if who == "organiser" and not caller["organiser"]:
            raise not_allowed()
        return caller, session

    # --- handlers: each returns (status, reply) ---------------------------------

    def health(self, caller, session, body, query):
        return 200, {"ok": True}

    def login_request(self, caller, session, body, query):
        return 200, self.club.request_login(body)

    def login(self, caller, session, body, query):
        return 200, self.club.login(body)

    def logout(self, caller, session, body, query):
        return 200, self.club.logout(session)

    def logout_all(self, caller, session, body, query):
        return 200, self.club.logout_all(caller)

    def members_list(self, caller, session, body, query):
        return 200, self.club.list_members()

    def members_add(self, caller, session, body, query):
        return 201, self.club.add_member(caller, body)

    def members_me(self, caller, session, body, query):
        return 200, self.club.me(caller)

    def members_update_me(self, caller, session, body, query):
        return 200, self.club.update_me(caller, body)

    def members_update(self, caller, session, body, query, member_id):
        return 200, self.club.update_member(caller, member_id, body)

    def members_switch_off(self, caller, session, body, query, member_id):
        return 200, self.club.switch_off(caller, member_id)

    def members_erase(self, caller, session, body, query, member_id):
        return 200, self.club.erase(caller, member_id)

    def trips_list(self, caller, session, body, query):
        past = query.get("past", "false").lower() in ("true", "1", "yes")
        return 200, self.club.list_trips(caller, past)

    def trips_create(self, caller, session, body, query):
        return 201, self.club.create_trip(caller, body)

    def trips_get(self, caller, session, body, query, trip_id):
        return 200, self.club.get_trip(caller, trip_id)

    def trips_update(self, caller, session, body, query, trip_id):
        return 200, self.club.update_trip(caller, trip_id, body)

    def trips_cancel(self, caller, session, body, query, trip_id):
        return 200, self.club.cancel_trip(caller, trip_id)

    def trips_signup(self, caller, session, body, query, trip_id):
        return 200, self.club.signup(caller, trip_id, body)

    def trips_dropout(self, caller, session, body, query, trip_id):
        return 200, self.club.dropout(caller, trip_id, body)

    def trips_accept(self, caller, session, body, query, trip_id):
        return 200, self.club.accept(caller, trip_id, body)

    def trips_remove_guest(self, caller, session, body, query, trip_id):
        return 200, self.club.remove_guest(caller, trip_id, body)

    def read_log(self, caller, session, body, query):
        return 200, self.club.read_log(query)

    def mail_failures(self, caller, session, body, query):
        return 200, {"failures": [failure_view(r) for r in failure_rows(self.club.db)]}

    def export(self, caller, session, body, query):
        return 200, export_all(self.club)


class Handler(BaseHTTPRequestHandler):
    app = None  # set by make_server
    protocol_version = "HTTP/1.1"

    def _serve(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                raise bad_input("The request body is too large.")
            raw = self.rfile.read(length) if length > 0 else b""
            status, reply = self.app.handle(self.command, self.path, self.headers, raw)
        except ApiError as e:
            status, reply = e.status, {"error": e.code, "message": e.message}
        except Exception:
            log.exception("Unexpected error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong on the server."}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _serve

    def log_message(self, fmt, *args):
        log.info("%s - %s", self.address_string(), fmt % args)


def make_server(app, port):
    handler = type("ClubHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server


def start_worker(app, interval=0.25):
    """Background work that happens at set times: reminders and mail retries."""
    stop = threading.Event()

    def run():
        while not stop.wait(interval):
            try:
                with app.lock:
                    with Transaction(app.club.db):
                        app.club.queue_due_reminders()
                    app.mailer.deliver_pending(app.club.db)
            except Exception:
                log.exception("Background work failed; will try again")

    thread = threading.Thread(target=run, name="club-worker", daemon=True)
    thread.start()

    def stop_worker():
        stop.set()
        thread.join()
    return stop_worker
