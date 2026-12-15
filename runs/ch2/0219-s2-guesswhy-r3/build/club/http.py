"""HTTP front end: routing, authentication, JSON in and out."""
import json
import logging
import re
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, members, trips
from .errors import ApiError, bad_request, forbidden

log = logging.getLogger("club")

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"


def _log_view(club, who, query):
    return {"log": list(club.data["log"])}


# (method, path pattern, who may call, handler(club, who, params, body, query))
ROUTES = [
    ("POST", r"/login/request", ANYONE, lambda c, w, p, b, q: auth.request_link(c, b)),
    ("POST", r"/login", ANYONE, lambda c, w, p, b, q: auth.log_in(c, b)),
    ("POST", r"/logout", MEMBER, None),  # handled specially: needs the raw header
    ("GET", r"/members", ORGANISER, lambda c, w, p, b, q: members.list_all(c)),
    ("POST", r"/members", ORGANISER, lambda c, w, p, b, q: (201, members.add(c, w, b))),
    ("PATCH", r"/members/(\d+)", ORGANISER, lambda c, w, p, b, q: members.update(c, w, p[0], b)),
    ("DELETE", r"/members/(\d+)", ORGANISER, lambda c, w, p, b, q: members.remove(c, w, p[0])),
    ("GET", r"/trips", MEMBER, lambda c, w, p, b, q: trips.list_trips(c, w, q)),
    ("POST", r"/trips", ORGANISER, lambda c, w, p, b, q: (201, trips.create(c, w, b))),
    ("GET", r"/trips/(\d+)", MEMBER, lambda c, w, p, b, q: trips.get_trip(c, w, p[0])),
    ("PATCH", r"/trips/(\d+)", ORGANISER, lambda c, w, p, b, q: trips.update(c, w, p[0], b)),
    ("POST", r"/trips/(\d+)/cancel", ORGANISER, lambda c, w, p, b, q: trips.cancel(c, w, p[0], b)),
    ("POST", r"/trips/(\d+)/signup", MEMBER, lambda c, w, p, b, q: trips.signup(c, w, p[0], b)),
    ("POST", r"/trips/(\d+)/dropout", MEMBER, lambda c, w, p, b, q: trips.dropout(c, w, p[0], b)),
    ("POST", r"/trips/(\d+)/accept", MEMBER, lambda c, w, p, b, q: trips.accept(c, w, p[0], b)),
    ("GET", r"/log", ORGANISER, lambda c, w, p, b, q: _log_view(c, w, q)),
    ("GET", r"/mail/failures", ORGANISER,
     lambda c, w, p, b, q: {"failures": c.mailer.failures()}),
]
ROUTES = [(m, re.compile(p + "$"), who, fn) for m, p, who, fn in ROUTES]


def handle(club, method, path, headers, raw_body):
    """Run one request. Returns (status, json-able body). Never raises."""
    try:
        parts = urlsplit(path)
        if method == "GET" and parts.path == "/health":
            return 200, {"status": "ok"}
        route, params, path_known = None, (), False
        for m, pattern, who, fn in ROUTES:
            match = pattern.match(parts.path)
            if match:
                path_known = True
                if m == method:
                    route, params = (who, fn), tuple(int(g) for g in match.groups())
                    break
        if route is None:
            raise ApiError(405 if path_known else 404, "No such call.")
        who, fn = route
        body = _parse_body(raw_body) if method in ("POST", "PATCH") else {}
        with club.lock:
            try:
                member = None
                if who != ANYONE:
                    member = auth.authenticate(club, headers.get("Authorization"))
                    if who == ORGANISER and not member["organiser"]:
                        raise forbidden("Only organisers can do this.")
                if parts.path == "/logout":
                    result = auth.log_out(club, headers.get("Authorization"))
                else:
                    result = fn(club, member, params, body, parse_qs(parts.query))
                if method != "GET":
                    club.mark()
                trips.send_all_due_reminders(club)
                club.commit()
            except Exception:
                club.rollback()
                raise
        status, payload = result if isinstance(result, tuple) else (200, result)
        return status, payload
    except ApiError as exc:
        return exc.status, {"error": exc.message}
    except Exception:
        log.error("unexpected error on %s %s\n%s", method, path, traceback.format_exc())
        return 500, {"error": "Something went wrong on our side. Please try again later."}


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError:
        raise bad_request("The request body must be valid JSON.")
    if not isinstance(body, dict):
        raise bad_request("The request body must be a JSON object.")
    return body


def make_server(club, port):
    class Handler(BaseHTTPRequestHandler):
        def _serve(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length).decode("utf-8", "replace") if length else ""
            status, payload = handle(club, self.command, self.path, self.headers, raw)
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_DELETE = _serve

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


def start_scheduler(club, interval=0.5):
    """Background thread for work due at a set time (reminders, mail retries), with no request."""
    def run():
        stop = threading.Event()
        while not stop.wait(interval):
            try:
                with club.lock:
                    try:
                        trips.send_all_due_reminders(club)
                        club.commit()
                    except Exception:
                        club.rollback()
                        raise
            except Exception:
                log.error("scheduler error\n%s", traceback.format_exc())

    threading.Thread(target=run, daemon=True, name="scheduler").start()
