"""The HTTP interface: JSON in, JSON out."""
import json
import logging
import os
import re
import signal
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auditlog, auth, bookings, mailer, members, transfer, trips
from .app import App
from .errors import Refused, StartupError

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, access):
    def register(function):
        ROUTES.append((method, re.compile(pattern), access, function))
        return function
    return register


class Request:
    def __init__(self, data, query, session, user):
        self.data, self.query, self.session, self.user = data, query, session, user


# --- logging in ---

@route("GET", "/health", ANYONE)
def health(app, request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(app, request):
    auth.request_link(app, request.data.get("email"))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", ANYONE)
def login(app, request):
    return 200, auth.log_in(app, request.data.get("token"))


@route("POST", "/logout", MEMBER)
def logout(app, request):
    auth.log_out(app, request.session)
    return 200, {}


@route("POST", "/logout/everywhere", MEMBER)
def logout_everywhere(app, request):
    members.sign_out_everywhere(app, request.user["id"])
    return 200, {}


@route("GET", "/me", MEMBER)
def me(app, request):
    return 200, members.view(request.user)


# --- members ---

@route("GET", "/members", ORGANISER)
def list_members(app, request):
    rows = app.db.all("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")
    return 200, {"members": [members.view(row) for row in rows]}


@route("POST", "/members", ORGANISER)
def add_member(app, request):
    return 201, {"id": members.add(app, request.user, request.data)}


@route("GET", r"/members/(\d+)", ORGANISER)
def show_member(app, request, member_id):
    return 200, members.view(members.get(app, member_id))


@route("PATCH", r"/members/(\d+)", ORGANISER)
def change_member(app, request, member_id):
    members.update(app, request.user, member_id, request.data)
    return 200, members.view(members.get(app, member_id))


@route("DELETE", r"/members/(\d+)", ORGANISER)
def remove_member(app, request, member_id):
    members.remove(app, request.user, member_id)
    return 200, {}


@route("POST", r"/members/(\d+)/erase", ORGANISER)
def erase_member(app, request, member_id):
    members.erase(app, request.user, member_id)
    return 200, {}


@route("POST", r"/members/(\d+)/logout", ORGANISER)
def logout_member(app, request, member_id):
    member = members.get(app, member_id)
    members.sign_out_everywhere(app, member["id"])
    auditlog.record(app, request.user, "signed_out_everywhere", member_id=member["id"])
    return 200, {}


# --- trips ---

@route("GET", "/trips", MEMBER)
def list_trips(app, request):
    past = request.query.get("past", "").lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(app, request.user, past)}


@route("POST", "/trips", ORGANISER)
def create_trip(app, request):
    return 201, {"id": trips.create(app, request.user, request.data)}


@route("GET", r"/trips/(\d+)", MEMBER)
def show_trip(app, request, trip_id):
    return 200, trips.detail(app, trips.get(app, trip_id), request.user)


@route("PATCH", r"/trips/(\d+)", ORGANISER)
def change_trip(app, request, trip_id):
    trips.update(app, request.user, trips.get(app, trip_id), request.data)
    return 200, trips.detail(app, trips.get(app, trip_id), request.user)


@route("POST", r"/trips/(\d+)/cancel", ORGANISER)
def cancel_trip(app, request, trip_id):
    trips.cancel(app, request.user, trips.get(app, trip_id), request.data)
    return 200, {}


def _subject(app, request):
    """Who a booking call is about: yourself, or, for organisers, `member_id`."""
    member_id = request.data.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == request.user["id"]):
        return request.user
    if not request.user["organiser"]:
        raise Refused("Only an organiser can do that for someone else.", 403)
    member = members.get(app, member_id)
    if not member["active"]:
        raise Refused("That person is no longer a member.")
    return member


@route("POST", r"/trips/(\d+)/signup", MEMBER)
def signup(app, request, trip_id):
    trip = trips.get(app, trip_id)
    return 200, bookings.sign_up(app, request.user, trip, _subject(app, request), request.data)


@route("POST", r"/trips/(\d+)/dropout", MEMBER)
def dropout(app, request, trip_id):
    trip = trips.get(app, trip_id)
    return 200, bookings.drop_out(app, request.user, trip, _subject(app, request))


@route("POST", r"/trips/(\d+)/accept", MEMBER)
def accept(app, request, trip_id):
    trip = trips.get(app, trip_id)
    return 200, bookings.accept(app, request.user, trip, _subject(app, request))


# --- records ---

@route("GET", "/log", ORGANISER)
def read_log(app, request):
    return 200, {"log": auditlog.entries(app)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(app, request):
    return 200, {"failures": mailer.failures(app)}


@route("GET", "/export", ORGANISER)
def export(app, request):
    auditlog.record(app, request.user, "data_exported")
    return 200, transfer.export(app)


def dispatch(app, method, target, headers, raw_body):
    """Find the route, check who is asking, and run it in one transaction."""
    url = urllib.parse.urlsplit(target)
    path = url.path.rstrip("/") or "/"
    matches = [(m, match, access, function) for m, pattern, access, function in ROUTES
               if (match := pattern.fullmatch(path))]
    if not matches:
        raise Refused("There is nothing at that address.", 404)
    for allowed, match, access, function in matches:
        if allowed == method:
            break
    else:
        raise Refused("That cannot be done with this address.", 405)

    try:
        data = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        raise Refused("The request body is not valid JSON.", 400) from None
    if not isinstance(data, dict):
        raise Refused("The request body must be a JSON object.", 400)

    scheme, _, session = headers.get("Authorization", "").partition(" ")
    session = session.strip() if scheme.lower() == "bearer" else ""
    with app.db.transaction():
        user = None
        if access != ANYONE:
            user = auth.member_for_session(app, session)
            if access == ORGANISER and not user["organiser"]:
                raise Refused("Only an organiser can do that.", 403)
        request = Request(data, dict(urllib.parse.parse_qsl(url.query)), session, user)
        return function(app, request, *(int(group) for group in match.groups()))


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None  # set by make_server

    def handle_call(self):
        try:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                raise Refused("The request is too large or malformed.", 413)
            status, reply = dispatch(self.app, self.command, self.path, self.headers,
                                     self.rfile.read(length))
            if self.command != "GET":
                self.app.worker.flush()
        except Refused as refusal:
            status, reply = refusal.status, refusal.body
        except Exception:
            logging.exception("Error handling %s %s", self.command,
                              urllib.parse.urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong on the server."}
        self.reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_call

    def reply(self, status, body):
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": message or "Bad request"})

    def log_message(self, *args):
        pass  # request lines are not errors, and need not be kept


def make_server(app, port):
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server


def _log_to(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for handler in (logging.StreamHandler(),
                    logging.FileHandler(os.path.join(data_dir, "errors.log"), encoding="utf-8")):
        handler.setFormatter(formatter)
        logging.getLogger().addHandler(handler)


def main():
    env = os.environ
    try:
        data_dir, port = env.get("DATA_DIR"), env.get("PORT")
        if not data_dir or not (port or "").isdigit():
            raise StartupError("set DATA_DIR to a folder for the data and PORT to a number")
        _log_to(data_dir)
        app = App(data_dir, env.get("ORGANISER_EMAIL", ""), env.get("MAIL_SENDER", ""),
                  env.get("IMPORT_FILE", ""))
        server = make_server(app, int(port))
        app.catch_up()
    except (StartupError, OSError, OverflowError) as problem:
        logging.error("Cannot start: %s", problem)
        return f"Cannot start: {problem}"
    app.worker.start()
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    print(f"Listening on http://127.0.0.1:{port}", file=sys.stderr, flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.worker.stop()
    return 0
