"""The HTTP server, the routes and the timer."""
import json
import os
import re
import threading
import time
import traceback
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from . import auth, config, members, rules, signups, trips, validate
from .clock import Clock
from .context import Context
from .errors import Refused
from .messages import Mailer
from .store import Store

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.25  # timed work has to happen within 2 seconds

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ROUTES = [(method, re.compile(pattern), who, handler) for method, pattern, who, handler in [
    ("POST", r"/login/request", ANYONE, auth.request_link),
    ("POST", r"/login", ANYONE, auth.login),
    ("GET", r"/members", ORGANISER, members.listing),
    ("POST", r"/members", ORGANISER, members.create),
    ("PATCH", r"/members/(\d{1,18})", ORGANISER, members.update),
    ("DELETE", r"/members/(\d{1,18})", ORGANISER, members.remove),
    ("GET", r"/trips", MEMBER, trips.listing),
    ("POST", r"/trips", ORGANISER, trips.create),
    ("GET", r"/trips/(\d{1,18})", MEMBER, trips.show),
    ("PATCH", r"/trips/(\d{1,18})", ORGANISER, trips.update),
    ("POST", r"/trips/(\d{1,18})/cancel", ORGANISER, trips.cancel),
    ("POST", r"/trips/(\d{1,18})/signup", MEMBER, signups.signup),
    ("POST", r"/trips/(\d{1,18})/accept", MEMBER, signups.accept),
    ("POST", r"/trips/(\d{1,18})/dropout", MEMBER, signups.dropout),
]]


class Service:
    def __init__(self, data_dir, settings, organiser_email):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.clock = Clock(data_dir)
        self.store = Store(data_dir)
        address = validate.email(organiser_email) if organiser_email else None
        self.config = replace(settings,
                              club_contact=settings.club_contact or address or "")
        with self.store.transaction() as db:
            if address and not db.execute("SELECT 1 FROM members WHERE email = ?",
                                          (address,)).fetchone():
                members.save(db, address, address.split("@")[0], "", True)
            if not db.execute("SELECT 1 FROM members WHERE organiser AND active").fetchone():
                raise SystemExit("set ORGANISER_EMAIL to the first organiser's address")

    def context(self, db):
        return Context(db, self.config, self.clock.now(), Mailer(db, self.config))

    def tick(self):
        """Do whatever the clock has made due."""
        with self.store.transaction() as db:
            ctx = self.context(db)
            rules.settle_all(db, ctx.mailer, ctx.config, ctx.now)

    def run_timer(self):
        while True:
            try:
                self.tick()
            except Exception:
                traceback.print_exc()
            time.sleep(TICK_SECONDS)

    def handle(self, method, target, authorization, body):
        url = urlsplit(target)
        path = url.path
        if method == "GET" and path == "/health":
            return 200, {"ok": True}
        for route_method, pattern, who, handler in ROUTES:
            match = pattern.fullmatch(path)
            if match and route_method == method:
                break
        else:
            raise Refused(404, "no such endpoint")
        # Bring trips up to date first, so the request sees the present state.
        self.tick()
        with self.store.transaction() as db:
            ctx = self.context(db)
            ctx.query = dict(parse_qsl(url.query))
            if who != ANYONE:
                ctx.user = auth.session_member(ctx, authorization)
                if who == ORGANISER and not ctx.user["organiser"]:
                    raise Refused(403, "only an organiser can do that")
            ctx.body = parse_body(body)
            return handler(ctx, *map(int, match.groups()))


def parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "the request body is not valid JSON")
    if not isinstance(body, dict):
        raise Refused(400, "the request body must be a JSON object")
    return body


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _serve(self):
        try:
            length = self.headers.get("Content-Length") or "0"
            if not re.fullmatch(r"\d{1,9}", length):
                raise Refused(400, "bad Content-Length")
            if int(length) > MAX_BODY:
                raise Refused(413, "the request is too large")
            status, reply = self.server.service.handle(
                self.command, self.path, self.headers.get("Authorization"),
                self.rfile.read(int(length)))
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "something went wrong on our side"}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def log_message(self, format, *args):
        pass  # request lines are noise, and may carry personal details


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def environment():
    """The service built from PORT, DATA_DIR and ORGANISER_EMAIL."""
    data_dir = Path(os.environ.get("DATA_DIR") or "data")
    return Service(data_dir, config.load(), os.environ.get("ORGANISER_EMAIL"))


def main():
    port = int(os.environ.get("PORT") or 8000)
    service = environment()
    server = Server(("127.0.0.1", port), Handler)
    server.service = service
    threading.Thread(target=service.run_timer, daemon=True).start()
    print(f"listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
