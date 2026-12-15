"""HTTP front end: routing, authentication, JSON in and out."""

import json
import logging
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import audit, auth, members, trips
from .errors import ApiError, bad_input

log = logging.getLogger("club")

NOBODY, MEMBER, ORGANISER = "nobody", "member", "organiser"

# (method, path pattern, who may call, handler)
ROUTES = [
    ("GET", r"/health", NOBODY, lambda *a: (200, {"status": "ok"})),
    ("POST", r"/login/request", NOBODY, auth.request_link),
    ("POST", r"/login", NOBODY, auth.login),
    ("POST", r"/logout", MEMBER, auth.logout),
    ("GET", r"/members", ORGANISER, members.list_members),
    ("POST", r"/members", ORGANISER, members.create_member),
    ("PATCH", r"/members/(?P<id>\d+)", ORGANISER, members.update_member),
    ("DELETE", r"/members/(?P<id>\d+)", ORGANISER, members.remove_member),
    ("GET", r"/trips", MEMBER, trips.list_trips),
    ("POST", r"/trips", ORGANISER, trips.create_trip),
    ("GET", r"/trips/(?P<id>\d+)", MEMBER, trips.show_trip),
    ("PATCH", r"/trips/(?P<id>\d+)", ORGANISER, trips.update_trip),
    ("POST", r"/trips/(?P<id>\d+)/cancel", ORGANISER, trips.cancel_trip),
    ("POST", r"/trips/(?P<id>\d+)/signup", MEMBER, trips.signup),
    ("POST", r"/trips/(?P<id>\d+)/dropout", MEMBER, trips.dropout),
    ("POST", r"/trips/(?P<id>\d+)/accept", MEMBER, trips.accept),
    ("GET", r"/log", ORGANISER, audit.read_log),
    ("GET", r"/mail/failures", ORGANISER, audit.mail_failures),
]
COMPILED = [(m, re.compile(p + r"\Z"), who, fn) for m, p, who, fn in ROUTES]


def dispatch(ctx, method, target, header, raw_body):
    """Run one call. Returns (status, body dict). Never raises."""
    try:
        parts = urlsplit(target)
        matches = [(m, rx.match(parts.path), who, fn) for m, rx, who, fn in COMPILED]
        matches = [x for x in matches if x[1]]
        if not matches:
            raise ApiError(404, "There is nothing at that address.")
        route = next((x for x in matches if x[0] == method), None)
        if not route:
            raise ApiError(405, "That method is not allowed here.")
        _, match, who, handler = route
        body = parse_body(raw_body)
        with ctx.transaction():
            actor, session = None, None
            if who != NOBODY:
                actor, session = auth.authenticate(ctx, header)
                if who == ORGANISER:
                    auth.require_organiser(actor)
            params = {"id": int(match.group("id")) if "id" in match.groupdict() else None,
                      "_session": session}
            return handler(ctx, actor, params, parse_qs(parts.query), body)
    except ApiError as err:
        return err.status, {"message": err.message}
    except Exception:
        log.exception("Unexpected error handling %s %s", method, target)
        return 500, {"message": "Something went wrong on our side, so please try again later."}


def parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError:
        raise bad_input("The request body must be valid JSON.")
    if not isinstance(body, dict):
        raise bad_input("The request body must be a JSON object.")
    return body


def make_handler(ctx):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def handle_any(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length).decode("utf-8", "replace") if length else ""
            status, payload = dispatch(ctx, self.command, self.path,
                                       self.headers.get("Authorization"), raw)
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = handle_any

        def log_message(self, fmt, *args):
            pass

    return Handler


def serve(ctx, port):
    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64
        allow_reuse_address = True

    return Server(("127.0.0.1", port), make_handler(ctx))


def run_scheduler(ctx, stop, interval=0.5):
    """Do timed work (reminders, mail retries) without needing a request."""
    def loop():
        while not stop.wait(interval):
            try:
                with ctx.transaction():
                    pass
            except Exception:
                log.exception("Scheduled work failed")
    thread = threading.Thread(target=loop, name="scheduler", daemon=True)
    thread.start()
    return thread
