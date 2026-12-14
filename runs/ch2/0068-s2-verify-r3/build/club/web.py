"""The JSON-over-HTTP interface."""

import json
import logging
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import accounts, bookings, trips
from .app import App
from .errors import Refused

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.25
log = logging.getLogger("club")

# Each handler takes (ctx, request) and returns (status, reply).

ROUTES = []


def route(method, pattern, who="member"):
    """`who` is "anyone" (no login), "member" (any login) or "organiser"."""

    def register(handler):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,18})")), who, handler))
        return handler

    return register


class Request:
    def __init__(self, body, query, ids, viewer):
        self.body = body
        self.query = query
        self.id = ids[0] if ids else None
        self.viewer = viewer


@route("GET", "/health", "anyone")
def health(ctx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(ctx, request):
    return 200, accounts.request_login(ctx, request.body)


@route("POST", "/login", "anyone")
def login(ctx, request):
    return 200, accounts.log_in(ctx, request.body)


@route("GET", "/members", "organiser")
def list_members(ctx, request):
    return 200, accounts.list_members(ctx)


@route("POST", "/members", "organiser")
def add_member(ctx, request):
    return 201, accounts.add_member(ctx, request.body)


@route("PATCH", "/members/{id}", "organiser")
def edit_member(ctx, request):
    return 200, accounts.edit_member(ctx, request.id, request.body)


@route("DELETE", "/members/{id}", "organiser")
def remove_member(ctx, request):
    return 200, accounts.remove_member(ctx, request.id)


@route("POST", "/trips", "organiser")
def create_trip(ctx, request):
    return 201, trips.create(ctx, request.viewer, request.body)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(ctx, request):
    return 200, trips.change(ctx, request.id, request.body)


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(ctx, request):
    return 200, trips.cancel(ctx, request.id)


@route("GET", "/trips")
def list_trips(ctx, request):
    include_past = request.query.get("include_past", [""])[0].lower() in ("1", "true", "yes")
    return 200, trips.show_all(ctx, request.viewer, include_past)


@route("GET", "/trips/{id}")
def show_trip(ctx, request):
    return 200, trips.show(ctx, request.id, request.viewer)


def _subject_of(ctx, request):
    """Whose booking this is about: the caller's, or (for organisers) the `member_id` sent."""
    member_id = request.body.get("member_id")
    if member_id is None or member_id == request.viewer["id"]:
        return request.viewer, False
    if not request.viewer["organiser"]:
        raise Refused(403, "Only organisers can change someone else's booking")
    return accounts.get_member(ctx, member_id), True


@route("POST", "/trips/{id}/signup")
def sign_up(ctx, request):
    member, by_organiser = _subject_of(ctx, request)
    trip = trips.get_trip(ctx, request.id)
    return 200, bookings.sign_up(ctx, trip, member, request.body, by_organiser)


@route("POST", "/trips/{id}/dropout")
def drop_out(ctx, request):
    member, by_organiser = _subject_of(ctx, request)
    return 200, bookings.drop_out(ctx, trips.get_trip(ctx, request.id), member, by_organiser)


@route("POST", "/trips/{id}/accept")
def accept(ctx, request):
    member, _ = _subject_of(ctx, request)
    return 200, bookings.accept(ctx, trips.get_trip(ctx, request.id), member)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drops clients that stall
    app = None

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong on our side"}
        else:
            try:
                self.app.tick()  # so that any email is in the outbox before we reply
            except Exception:
                log.exception("could not send email yet; will retry")
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _handle

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length") from None
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "Request is too large")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not valid JSON") from None
        if not isinstance(body, dict):
            raise Refused(400, "The request body must be a JSON object")
        return body

    def _dispatch(self):
        body = self._body()
        url = urlsplit(self.path)
        for method, pattern, who, handler in ROUTES:
            match = pattern.fullmatch(url.path)
            if method == self.command and match:
                break
        else:
            raise Refused(404, "There is nothing at that address")
        with self.app.work() as ctx:
            viewer = None
            if who != "anyone":
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                viewer = accounts.member_for_session(ctx, session.strip() if scheme == "Bearer" else "")
                if who == "organiser" and not viewer["organiser"]:
                    raise Refused(403, "Only organisers can do that")
            ids = [int(group) for group in match.groups()]
            return handler(ctx, Request(body, parse_qs(url.query), ids, viewer))

    def log_message(self, format, *args):
        # The default log goes to stderr for every request; we only log errors.
        pass


def _run_clock(app):
    while True:
        try:
            app.tick()
        except Exception:
            log.exception("timed work failed; will retry")
        time.sleep(TICK_SECONDS)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        raise SystemExit("Set PORT (a number) and DATA_DIR before starting.") from None
    Handler.app = App(data_dir, os.environ.get("ORGANISER_EMAIL", "").strip().lower())
    server = Server(("127.0.0.1", port), Handler)
    threading.Thread(target=_run_clock, args=(Handler.app,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
