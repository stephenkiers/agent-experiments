"""HTTP layer: JSON in, JSON out, routes mapped onto the functions in service.py.

`App.request()` does all the work and knows nothing about sockets, so it can
be exercised directly; `make_server()` wraps it in a standard-library HTTP
server.
"""

import json
import re
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import service
from .service import ApiError

MAX_BODY = 64 * 1024


# Each handler gets (tx, actor, args, body, now). `actor` is the logged-in
# member, or None for the calls that don't need a login.
PUBLIC = {
    "login_request": lambda tx, actor, args, body, now: service.request_login(tx, body, now),
    "login": lambda tx, actor, args, body, now: service.login(tx, body, now),
}

MEMBER = {
    "me": lambda tx, actor, args, body, now: service.get_member(tx, actor, actor["id"]),
    "list_members": lambda tx, actor, args, body, now: service.list_members(tx, actor),
    "add_member": lambda tx, actor, args, body, now: service.add_member(tx, actor, body, now),
    "get_member": lambda tx, actor, args, body, now: service.get_member(tx, actor, *args),
    "delete_member": lambda tx, actor, args, body, now: service.delete_member(tx, actor, *args, now),
    "list_trips": lambda tx, actor, args, body, now: service.list_trips(tx, actor, now),
    "create_trip": lambda tx, actor, args, body, now: service.create_trip(tx, actor, body, now),
    "get_trip": lambda tx, actor, args, body, now: service.get_trip(tx, actor, *args, now),
    "update_trip": lambda tx, actor, args, body, now: service.update_trip(tx, actor, *args, body, now),
    "cancel_trip": lambda tx, actor, args, body, now: service.cancel_trip(tx, actor, *args, now),
    "signup": lambda tx, actor, args, body, now: service.signup(tx, actor, *args, now),
    "dropout": lambda tx, actor, args, body, now: service.dropout(tx, actor, *args, now),
}

# (method, path pattern, handler name). Path parameters are integer ids.
ROUTES = [
    ("GET", r"/health", "health"),
    ("POST", r"/login/request", "login_request"),
    ("POST", r"/login", "login"),
    ("POST", r"/logout", "logout"),
    ("GET", r"/me", "me"),
    ("GET", r"/members", "list_members"),
    ("POST", r"/members", "add_member"),
    ("GET", r"/members/(\d+)", "get_member"),
    ("DELETE", r"/members/(\d+)", "delete_member"),
    ("GET", r"/trips", "list_trips"),
    ("POST", r"/trips", "create_trip"),
    ("GET", r"/trips/(\d+)", "get_trip"),
    ("PATCH", r"/trips/(\d+)", "update_trip"),
    ("POST", r"/trips/(\d+)/cancel", "cancel_trip"),
    ("POST", r"/trips/(\d+)/signup", "signup"),
    ("POST", r"/trips/(\d+)/dropout", "dropout"),
]
ROUTES = [(method, re.compile(pattern + r"/?"), name) for method, pattern, name in ROUTES]

# Calls that create something answer 201; every other success is 200.
CREATED = {"add_member", "create_trip"}


def route(method, path):
    """Return (handler name, integer path args), or raise 404/405."""
    path = path.split("?", 1)[0]
    path_known = False
    for route_method, pattern, name in ROUTES:
        match = pattern.fullmatch(path)
        if match:
            path_known = True
            if route_method == method:
                return name, [int(a) for a in match.groups()]
    if path_known:
        raise ApiError(405, "method not allowed")
    raise ApiError(404, "not found")


class App:
    """Binds the store and clock to the service: one transaction per request."""

    def __init__(self, store, clock):
        self.store = store
        self.clock = clock

    def request(self, method, path, session, body):
        """Handle one request; returns (status, JSON-able reply). Never raises."""
        try:
            name, args = route(method, path)
            return (201 if name in CREATED else 200), self._call(name, args, session, body)
        except ApiError as e:
            return e.status, {"error": e.message}
        except Exception:  # Never leave the client without an answer.
            traceback.print_exc()
            return 500, {"error": "internal error"}

    def _call(self, name, args, session, body):
        if name == "health":
            return {"ok": True}
        now = self.clock.now()
        with self.store.transaction() as tx:
            if name in PUBLIC:
                return PUBLIC[name](tx, None, args, body, now)
            actor = service.authenticate(tx, session)
            if name == "logout":
                return service.logout(tx, session)
            return MEMBER[name](tx, actor, args, body, now)


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "ClubTrips/1"

        def log_message(self, fmt, *args):  # Keep the console quiet.
            pass

        def _reply(self, status, payload):
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_body(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                raise ApiError(413, "request body too large")
            raw = self.rfile.read(length) if length else b""
            if not raw.strip():
                return {}
            try:
                return json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, "the request body is not valid JSON")

        def _session(self):
            scheme, _, token = self.headers.get("Authorization", "").partition(" ")
            return token.strip() if scheme.lower() == "bearer" else ""

        def _dispatch(self, method):
            try:
                body = self._read_body()
            except (ApiError, ValueError) as e:
                status = e.status if isinstance(e, ApiError) else 400
                self.close_connection = True
                self._reply(status, {"error": getattr(e, "message", "bad request")})
                return
            self._reply(*app.request(method, self.path, self._session(), body))

        def send_error(self, code, message=None, explain=None):
            # Errors raised by the standard library itself (malformed request
            # lines, oversized headers) also get a JSON body.
            self.close_connection = True
            self._reply(code, {"error": message or self.responses.get(code, ("error",))[0]})

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PATCH(self):
            self._dispatch("PATCH")

        def do_DELETE(self):
            self._dispatch("DELETE")

        def do_PUT(self):
            self._dispatch("PUT")

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(app, host, port):
    return Server((host, port), make_handler(app))


def start_scheduler(store, clock, interval=0.25):
    """Start a background thread that does timed work (reminders) as the clock passes it.

    Returns an Event; set it to stop the thread.
    """
    stop = threading.Event()

    def loop():
        while not stop.wait(interval):
            try:
                now = clock.now()
                if store.peek(lambda state: service.reminders_due(state, now)):
                    with store.transaction() as tx:
                        service.send_due_reminders(tx, now)
            except Exception:
                traceback.print_exc()

    threading.Thread(target=loop, name="scheduler", daemon=True).start()
    return stop
