"""HTTP: routing, JSON in and out, and who may call what."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import accounts, trips
from .errors import ApiError

MAX_BODY_BYTES = 64 * 1024
PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
ROUTES = []


def route(method, path, access):
    """Register a handler. `{id}` in the path is passed to it as an integer."""
    pattern = re.compile(path.replace("{id}", r"([0-9]{1,18})"))

    def register(handler):
        ROUTES.append((method, pattern, access, handler))
        return handler
    return register


# Public handlers get (server, body) and manage their own transactions.
# The others get (call, *ids) and run inside one.

@route("GET", "/health", PUBLIC)
def health(server, body):
    return 200, {"ok": True}


@route("POST", "/login/request", PUBLIC)
def request_login(server, body):
    accounts.request_login(server.store, server.clock, server.login_url, body)
    return 200, {}


@route("POST", "/login", PUBLIC)
def log_in(server, body):
    return 200, accounts.log_in(server.store, server.clock, body)


@route("POST", "/logout", MEMBER)
def log_out(call):
    accounts.log_out(call.db, call.session)
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(call):
    return 200, {"members": accounts.list_members(call.db)}


@route("POST", "/members", ORGANISER)
def add_member(call):
    return 201, {"id": accounts.add_member(call.db, call.body)}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(call, member_id):
    accounts.remove_member(call.db, call.now, member_id)
    return 200, {}


@route("POST", "/trips", ORGANISER)
def create_trip(call):
    return 201, {"id": trips.create(call.db, call.now, call.body)}


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(call, trip_id):
    trips.update(call.db, call.now, trip_id, call.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(call, trip_id):
    trips.cancel(call.db, call.now, trip_id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(call):
    return 200, {"trips": trips.list_all(call.db, call.member)}


@route("GET", "/trips/{id}", MEMBER)
def view_trip(call, trip_id):
    return 200, trips.view(call.db, trip_id, call.member)


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(call, trip_id):
    return 200, trips.sign_up(call.db, call.now, trip_id, call.member)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(call, trip_id):
    trips.drop_out(call.db, call.now, trip_id, call.member)
    return 200, {}


class Call:
    """What a logged-in handler works with."""

    def __init__(self, db, now, session, member, body):
        self.db = db
        self.now = now
        self.session = session
        self.member = member
        self.body = body


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, store, clock, login_url):
        super().__init__(address, Handler)
        self.store = store
        self.clock = clock
        self.login_url = login_url


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def do_GET(self):
        try:
            status, reply = self._dispatch()
        except ApiError as error:
            status, reply = error.status, {"error": error.message}
        except Exception:
            logging.exception("Failed: %s %s", self.command, self.path.split("?")[0])
            status, reply = 500, {"error": "Something went wrong"}
        self._reply(status, reply)

    do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

    def _dispatch(self):
        raw = self._read_body()
        path = self.path.split("?")[0]
        matches = [(method, access, handler, match)
                   for method, pattern, access, handler in ROUTES
                   if (match := pattern.fullmatch(path))]
        if not matches:
            raise ApiError(404, "Not found")
        for method, access, handler, match in matches:
            if method == self.command:
                break
        else:
            raise ApiError(405, "Method not allowed")

        if access == PUBLIC:
            return handler(self.server, self._parse(raw))
        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        with self.server.store.transaction() as db:
            now = self.server.clock.now()
            member = None
            if scheme.lower() == "bearer":
                member = accounts.member_for_session(db, session.strip(), now)
            if member is None:
                raise ApiError(401, "Please log in")
            if access == ORGANISER and not member["organiser"]:
                raise ApiError(403, "Only an organiser can do that")
            call = Call(db, now, session.strip(), member, self._parse(raw))
            return handler(call, *map(int, match.groups()))

    def _read_body(self):
        # Read before anything can be refused, so the client gets the reply.
        length = self.headers.get("Content-Length", "0").strip()
        if "Transfer-Encoding" in self.headers:
            raise ApiError(411, "Send a Content-Length")
        if not re.fullmatch(r"[0-9]{1,10}", length):
            raise ApiError(400, "Bad Content-Length")
        if int(length) > MAX_BODY_BYTES:
            raise ApiError(413, "Request body is too large")
        return self.rfile.read(int(length))

    def _parse(self, raw):
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            raise ApiError(400, "Request body is not valid JSON") from None
        if not isinstance(body, dict):
            raise ApiError(400, "Request body must be a JSON object")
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
        # The standard library's own refusals, as JSON like the rest.
        self._reply(code, {"error": message or "Bad request"})

    def log_message(self, format, *args):
        logging.debug(format, *args)
