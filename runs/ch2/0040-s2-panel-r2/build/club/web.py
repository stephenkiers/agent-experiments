"""The HTTP side: routes, JSON in and out, and starting the server."""

import json
import os
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, history, members, reminders, trips
from .clock import Clock
from .config import Config
from .db import Database
from .errors import Refused
from .mail import Mailer
from .senders import load_sender

MAX_BODY = 64 * 1024


class App:
    def __init__(self, data_dir, organiser_email, sender_name=None):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.clock = Clock(data_dir)
        self.config = Config(data_dir, organiser_email)
        self.db = Database(data_dir / "club.db")
        sender = load_sender(sender_name or self.config["mail_sender"], data_dir)
        self.mailer = Mailer(self.db, self.config, self.clock, sender)
        with self.db.transaction() as tx:
            members.ensure_first_organiser(tx, organiser_email)

    def run_timer(self):
        """Timed work. Twice a second is well within the 2 seconds allowed."""
        while True:
            try:
                with self.db.transaction() as tx:
                    reminders.send_due(self, tx)
            except Exception:
                traceback.print_exc()
            time.sleep(0.5)


# Each handler takes (app, tx, request, *ids from the path) and returns the reply,
# or (status, reply). `access` is who may call: anyone, a member or an organiser.
ROUTES = []


def route(method, pattern, access="member"):
    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,15})"))
        ROUTES.append((method, regex, access, handler))
        return handler
    return register


@route("GET", "/health", "anyone")
def health(app, tx, request):
    return {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(app, tx, request):
    return auth.request_link(app, tx, request.data)


@route("POST", "/login", "anyone")
def login(app, tx, request):
    return auth.log_in(app, tx, request.data)


@route("POST", "/logout")
def logout(app, tx, request):
    return auth.log_out(tx, request.member, request.authorization, request.data)


@route("GET", "/members", "organiser")
def list_members(app, tx, request):
    return members.listing(tx)


@route("POST", "/members", "organiser")
def add_member(app, tx, request):
    return 201, members.add(app, tx, request.member, request.data)


@route("PATCH", "/members/{id}")
def change_member(app, tx, request, member_id):
    return members.update(app, tx, request.member, member_id, request.data)


@route("DELETE", "/members/{id}", "organiser")
def remove_member(app, tx, request, member_id):
    return members.remove(app, tx, request.member, member_id)


@route("GET", "/trips")
def list_trips(app, tx, request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return trips.listing(app, tx, request.member, past)


@route("POST", "/trips", "organiser")
def create_trip(app, tx, request):
    return 201, trips.create(app, tx, request.member, request.data)


@route("GET", "/trips/{id}")
def show_trip(app, tx, request, trip_id):
    return trips.view(app, tx, request.member, bookings.get_trip(tx, trip_id), detail=True)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(app, tx, request, trip_id):
    return trips.update(app, tx, request.member, trip_id, request.data)


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(app, tx, request, trip_id):
    return trips.cancel(app, tx, request.member, trip_id, request.data)


@route("POST", "/trips/{id}/signup")
def sign_up(app, tx, request, trip_id):
    return bookings.sign_up(app, tx, request.member, trip_id, request.data)


@route("POST", "/trips/{id}/dropout")
def drop_out(app, tx, request, trip_id):
    return bookings.drop_out(app, tx, request.member, trip_id, request.data)


@route("POST", "/trips/{id}/accept")
def accept(app, tx, request, trip_id):
    return bookings.accept(app, tx, request.member, trip_id, request.data)


@route("GET", "/log", "organiser")
def read_log(app, tx, request):
    def wanted(name):
        value = request.query.get(name, [""])[0]
        return int(value) if re.fullmatch(r"\d{1,15}", value) else None
    return {"log": history.entries(app, tx, wanted("trip_id"), wanted("member_id"))}


@route("GET", "/mail/failures", "organiser")
def mail_failures(app, tx, request):
    return {"failures": app.mailer.failures(tx)}


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds, so a stalled client cannot hold a thread for ever
    member = None

    def do_GET(self):
        self.handle_api()

    do_POST = do_PATCH = do_DELETE = do_PUT = do_GET

    def handle_api(self):
        app = self.server.app
        try:
            status, reply = self.dispatch(app)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "something went wrong on the server"}
        if self.command != "GET":
            app.mailer.flush()
        body = json.dumps(reply, ensure_ascii=False).encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def dispatch(self, app):
        url = urlsplit(self.path)
        path = url.path.rstrip("/") or "/"
        self.query = parse_qs(url.query)
        matches = [(method, regex.fullmatch(path), access, handler)
                   for method, regex, access, handler in ROUTES if regex.fullmatch(path)]
        if not matches:
            raise Refused(404, "not found")
        for method, match, access, handler in matches:
            if method == self.command:
                break
        else:
            raise Refused(405, "method not allowed")
        self.data = self.read_body()  # before the transaction: clients can be slow
        self.authorization = self.headers.get("Authorization")
        with app.db.transaction() as tx:
            if access != "anyone":
                self.member = auth.member_for_header(app, tx, self.authorization)
                if access == "organiser" and not self.member["organiser"]:
                    raise Refused(403, "only an organiser can do that")
            result = handler(app, tx, self, *(int(group) for group in match.groups()))
        return result if isinstance(result, tuple) else (200, result)

    def read_body(self):
        length = self.headers.get("Content-Length", "0")
        if not length.isdigit() or int(length) > MAX_BODY:
            raise Refused(413, "the request is too large")
        raw = self.rfile.read(int(length))
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
            json.dumps(data, ensure_ascii=False).encode("utf-8")  # rejects lone surrogates
        except (ValueError, RecursionError):
            raise Refused(400, "the request body is not valid JSON") from None
        if not isinstance(data, dict):
            raise Refused(400, "the request body must be a JSON object")
        return data

    def log_message(self, format, *args):
        pass  # errors are printed where they happen; routine requests are not logged


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port, app):
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app


def main():
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL")
               if not os.environ.get(name)]
    if missing:
        sys.exit(f"please set {', '.join(missing)} (see README.md)")
    app = App(Path(os.environ["DATA_DIR"]), os.environ["ORGANISER_EMAIL"],
              os.environ.get("MAIL_SENDER"))
    server = Server(int(os.environ["PORT"]), app)
    app.mailer.start()
    threading.Thread(target=app.run_timer, daemon=True, name="timer").start()
    print(f"listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
