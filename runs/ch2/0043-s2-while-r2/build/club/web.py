"""The HTTP layer: routes, who may call them, and the reminder timer."""

import json
import logging
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, fields, members, reminders, trips
from .errors import Refused
from .store import Store

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ROUTES = []


def route(method, path, who):
    """Register a handler. `{id}` in the path is passed to it as a number."""
    pattern = re.compile(path.replace("{id}", r"(\d{1,15})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler

    return register


# Handlers take (tx, request) and return (status, reply).

@route("GET", "/health", ANYONE)
def health(tx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def request_link(tx, request):
    members.send_login_link(tx, fields.text(request.body, "email"))
    return 200, {}


@route("POST", "/login", ANYONE)
def log_in(tx, request):
    return 200, members.log_in(tx, fields.text(request.body, "token"))


@route("GET", "/members", ORGANISER)
def list_members(tx, request):
    return 200, {"members": members.listing(tx)}


@route("POST", "/members", ORGANISER)
def add_member(tx, request):
    body = request.body
    member_id = members.add(
        tx,
        fields.text(body, "email"),
        fields.text(body, "name", limit=100),
        fields.text(body, "phone", limit=50, required=False),
        fields.flag(body, "organiser"),
    )
    return 201, {"id": member_id}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(tx, request):
    members.remove(tx, request.id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(tx, request):
    include_past = request.query.get("past") == ["true"]
    return 200, {"trips": trips.listing(tx, request.member, include_past)}


@route("POST", "/trips", ORGANISER)
def create_trip(tx, request):
    return 201, {"id": trips.create(tx, **fields.trip(request.body, tx.config.zone))}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(tx, request):
    return 200, trips.detail(tx, request.id, request.member)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(tx, request):
    trips.update(tx, request.id, fields.trip(request.body, tx.config.zone, partial=True))
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(tx, request):
    trips.cancel(tx, request.id)
    return 200, {}


def _subject(tx, request):
    """Whose booking this is about: the caller's, or another member's if an organiser says so."""
    member_id = request.body.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == request.member["id"]):
        return request.member, False
    if not request.member["organiser"]:
        raise Refused(403, "Only an organiser can do this for someone else.")
    if type(member_id) is not int or not 0 < member_id < 10**15:
        raise Refused(400, "'member_id' must be a member's number.")
    return members.active_member(tx, member_id), True


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(tx, request):
    member, by_organiser = _subject(tx, request)
    guest = fields.guest(request.body) if "guest_name" in request.body else bookings.KEEP
    return 200, bookings.sign_up(tx, request.id, member, guest, by_organiser)


@route("POST", "/trips/{id}/accept", MEMBER)
def accept_place(tx, request):
    member, by_organiser = _subject(tx, request)
    return 200, bookings.accept(tx, request.id, member, by_organiser)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(tx, request):
    member, by_organiser = _subject(tx, request)
    bookings.drop_out(tx, request.id, member, by_organiser)
    return 200, {}


class Request:
    def __init__(self, body, query, resource_id):
        self.body = body
        self.query = query
        self.id = resource_id
        self.member = None


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds a client may stall before being dropped

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_DELETE = do_GET

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("Failed on %s %s", self.command, self.path)
            status, reply = 500, {"error": "Something went wrong on our side."}
        self._reply(status, reply)

    def _dispatch(self):
        url = urlsplit(self.path)
        matches = [(r, m) for r in ROUTES if (m := r[1].fullmatch(url.path))]
        if not matches:
            raise Refused(404, "Not found.")
        for (method, _, who, handler), match in matches:
            if method == self.command:
                break
        else:
            raise Refused(405, "Method not allowed.")
        # Read the body before taking the lock, so a slow client holds nobody up.
        resource_id = int(match[1]) if match.groups() else None
        request = Request(self._body(), parse_qs(url.query), resource_id)
        with self.server.store.transaction() as tx:
            if who != ANYONE:
                request.member = members.for_session(tx, self._session())
                if who == ORGANISER and not request.member["organiser"]:
                    raise Refused(403, "Only organisers can do that.")
            return handler(tx, request)

    def _session(self):
        scheme, _, value = self.headers.get("Authorization", "").partition(" ")
        return value.strip() if scheme.lower() == "bearer" else ""

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length.") from None
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "Request body too large.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The body must be a JSON object.")
        return body

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library itself are JSON too."""
        self.close_connection = True
        self._reply(code, {"error": message or self.responses[code][0]})

    def log_message(self, format, *args):
        log.debug(format, *args)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port, store):
        self.store = store
        super().__init__(("127.0.0.1", port), Handler)


def run_timer(store):
    """Send due reminders (and retry any unwritten mail) for as long as the server runs."""
    while True:
        try:
            with store.transaction() as tx:
                reminders.send_due(tx)
        except Exception:
            log.exception("Reminder run failed; will try again")
        time.sleep(TICK_SECONDS)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [n for n in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(n)]
    if missing:
        raise SystemExit(f"Please set {', '.join(missing)} (see README.md).")
    store = Store(os.environ["DATA_DIR"])
    with store.transaction() as tx:
        members.ensure_first_organiser(tx, os.environ["ORGANISER_EMAIL"])
    server = Server(int(os.environ["PORT"]), store)
    threading.Thread(target=run_timer, args=(store,), daemon=True).start()
    log.info("Listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
