"""JSON over HTTP: routing, who may call what, and starting the server."""

import json
import os
import re
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, timed, trips
from .errors import Refused
from .store import Store

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5

ROUTES = []


def route(method, pattern, access="member"):
    """access: "anyone", "member" (logged in) or "organiser"."""
    def register(handler):
        regex = re.compile("^" + pattern.replace("{id}", r"(\d{1,18})") + "$")
        ROUTES.append((method, regex, access, handler))
        return handler
    return register


# Each handler gets (ctx, actor, body, query, *ids) and returns (status, reply).

@route("GET", "/health", "anyone")
def health(ctx, actor, body, query):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(ctx, actor, body, query):
    members.request_login(ctx, body)
    return 200, {}


@route("POST", "/login", "anyone")
def login(ctx, actor, body, query):
    return 200, members.log_in(ctx, body)


@route("GET", "/me")
def me(ctx, actor, body, query):
    return 200, members.public(actor)


@route("GET", "/members", "organiser")
def list_members(ctx, actor, body, query):
    return 200, {"members": members.list_all(ctx)}


@route("POST", "/members", "organiser")
def add_member(ctx, actor, body, query):
    return 201, {"id": members.add(ctx, body)}


@route("PATCH", "/members/{id}")
def update_member(ctx, actor, body, query, member_id):
    members.update(ctx, actor, member_id, body)
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(ctx, actor, body, query, member_id):
    members.remove(ctx, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(ctx, actor, body, query):
    include_past = query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(ctx, actor, include_past)}


@route("POST", "/trips", "organiser")
def create_trip(ctx, actor, body, query):
    return 201, {"id": trips.create(ctx, actor, body)}


@route("GET", "/trips/{id}")
def get_trip(ctx, actor, body, query, trip_id):
    return 200, trips.detail(ctx, actor, trip_id)


@route("PATCH", "/trips/{id}", "organiser")
def update_trip(ctx, actor, body, query, trip_id):
    trips.update(ctx, trip_id, body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(ctx, actor, body, query, trip_id):
    trips.cancel(ctx, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def sign_up(ctx, actor, body, query, trip_id):
    return 200, bookings.sign_up(ctx, actor, trip_id, body)


@route("POST", "/trips/{id}/dropout")
def drop_out(ctx, actor, body, query, trip_id):
    bookings.drop_out(ctx, actor, trip_id, body)
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(ctx, actor, body, query, trip_id):
    return 200, bookings.accept(ctx, actor, trip_id, body)


def dispatch(store, method, target, session, raw_body):
    url = urlsplit(target)
    matches = [(m, regex.match(url.path), access, handler) for m, regex, access, handler in ROUTES]
    matches = [found for found in matches if found[1]]
    if not matches:
        raise Refused(404, "There is nothing at that address")
    for route_method, match, access, handler in matches:
        if route_method == method:
            break
    else:
        raise Refused(405, "That method is not allowed here")

    try:
        body = json.loads(raw_body.decode("utf-8")) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        raise Refused(400, "The request body is not valid JSON") from None
    if not isinstance(body, dict):
        raise Refused(400, "The request body must be a JSON object")

    # Bring timed work up to date first, so the request sees the world as it is now.
    with store.transaction() as ctx:
        timed.run_due(ctx)
    with store.transaction() as ctx:
        actor = None
        if access != "anyone":
            actor = members.from_session(ctx, session)
            if access == "organiser" and not actor["organiser"]:
                raise Refused(403, "Only organisers can do that")
        reply = handler(ctx, actor, body, parse_qs(url.query), *map(int, match.groups()))
        timed.run_due(ctx)  # e.g. a reminder for a place just given out
    return reply


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _handle(self):
        try:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                raise Refused(413, "The request body is too large or its length is wrong")
            raw_body = self.rfile.read(length)
            scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            status, reply = dispatch(self.server.store, self.command, self.path, session, raw_body)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "Something went wrong on our side"}

        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def log_request(self, code="-", size="-"):
        pass  # keep login details and personal data out of the logs


class Server(ThreadingHTTPServer):
    request_queue_size = 64  # many members may open an email at the same moment


def run_timer(store, stop):
    while not stop.wait(TICK_SECONDS):
        try:
            with store.transaction() as ctx:
                timed.run_due(ctx)
        except Exception:
            traceback.print_exc()  # try again next tick


def open_store(data_dir, organiser_email):
    store = Store(data_dir)
    with store.transaction() as ctx:
        members.ensure_first_organiser(ctx, organiser_email)
    return store


def main():
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(name)]
    if missing:
        sys.exit(f"Please set {', '.join(missing)}. See README.md.")
    store = open_store(os.environ["DATA_DIR"], os.environ["ORGANISER_EMAIL"])

    server = Server(("127.0.0.1", int(os.environ["PORT"])), Handler)
    server.store = store
    stop = threading.Event()
    threading.Thread(target=run_timer, args=(store, stop), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
