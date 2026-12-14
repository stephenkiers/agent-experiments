"""HTTP: routing, who may call what, and JSON in and out."""
import json
import re
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, scheduled, trips, validate
from .errors import Refused, not_found

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5
ROUTES = []


def route(method, pattern, who="member"):
    """who: "anyone" (no login), "member" (any login) or "organiser"."""

    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,12})"))
        ROUTES.append((method, regex, who, handler))
        return handler

    return register


# Each handler gets (ctx, request) and returns (status, reply).


@route("POST", "/login/request", "anyone")
def login_request(ctx, request):
    auth.request_link(ctx, request.body.get("email"))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", "anyone")
def login(ctx, request):
    return 200, auth.log_in(ctx, request.body.get("token"))


@route("GET", "/members", "organiser")
def list_members(ctx, request):
    return 200, {"members": members.listing(ctx)}


@route("POST", "/members", "organiser")
def add_member(ctx, request):
    return 201, {"id": members.add(ctx, request.body)}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(ctx, request):
    members.remove(ctx, request.id)
    return 200, {}


@route("GET", "/trips")
def list_trips(ctx, request):
    include_past = request.query.get("past", [""])[0].lower() in ("true", "1", "yes")
    return 200, {"trips": trips.listing(ctx, request.member, include_past)}


@route("POST", "/trips", "organiser")
def create_trip(ctx, request):
    return 201, {"id": trips.create(ctx, request.body, request.member)}


@route("GET", "/trips/{id}")
def show_trip(ctx, request):
    return 200, trips.detail(ctx, request.id, request.member)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(ctx, request):
    trips.change(ctx, request.id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(ctx, request):
    trips.cancel(ctx, request.id)
    return 200, {}


def _subject(ctx, request):
    """The member a booking call is about: the caller, or `member_id` from an organiser."""
    member_id = request.body.get("member_id")
    if member_id is None:
        return request.member, False
    validate.whole_number(member_id, "member_id")
    if member_id == request.member["id"]:
        return request.member, False
    if not request.member["organiser"]:
        raise Refused("Only an organiser can do that for someone else.", 403)
    return members.find_active(ctx, member_id), True


@route("POST", "/trips/{id}/signup")
def sign_up(ctx, request):
    trip = trips.find(ctx, request.id)
    member, by_organiser = _subject(ctx, request)
    return 200, bookings.sign_up(ctx, trip, member, request.body, by_organiser)


@route("POST", "/trips/{id}/dropout")
def drop_out(ctx, request):
    trip = trips.find(ctx, request.id)
    member, by_organiser = _subject(ctx, request)
    return 200, bookings.drop_out(ctx, trip, member, by_organiser)


@route("POST", "/trips/{id}/accept")
def accept(ctx, request):
    trip = trips.find(ctx, request.id)
    member, by_organiser = _subject(ctx, request)
    return 200, bookings.accept(ctx, trip, member, by_organiser)


class Request:
    def __init__(self, query, body):
        self.query = query
        self.body = body
        self.id = None
        self.member = None


class Handler(BaseHTTPRequestHandler):
    app = None  # set by serve()
    timeout = 30

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "Something went wrong. Please try again."}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refused("The request is too large or badly formed.", 413)
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused("The request body is not valid JSON.")
        if not isinstance(body, dict):
            raise Refused("The request body must be a JSON object.")
        return body

    def _dispatch(self):
        url = urlsplit(self.path)
        if self.command == "GET" and url.path == "/health":
            return 200, {"ok": True}
        for method, regex, who, handler in ROUTES:
            match = regex.fullmatch(url.path)
            if method != self.command or not match:
                continue
            request = Request(parse_qs(url.query), self._read_body())
            if match.groups():
                request.id = int(match.group(1))
            with self.app.transaction() as ctx:
                if who != "anyone":
                    scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                    request.member = auth.member_for_session(
                        ctx, session.strip() if scheme.lower() == "bearer" else None
                    )
                    if who == "organiser" and not request.member["organiser"]:
                        raise Refused("Only an organiser can do that.", 403)
                # Before and after: what was already due goes out on the old
                # state, and what this request makes due goes out at once.
                scheduled.run(ctx)
                result = handler(ctx, request)
                scheduled.run(ctx)
            return result
        raise not_found("page")

    def log_message(self, format, *args):
        pass  # request lines can carry personal details


class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True


def _tick(app):
    while True:
        try:
            app.run_due_work()
        except Exception:
            traceback.print_exc()
        time.sleep(TICK_SECONDS)


def serve(app, port):
    Handler.app = app
    server = Server(("127.0.0.1", port), Handler)
    threading.Thread(target=_tick, args=(app,), daemon=True).start()
    print(f"Listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
