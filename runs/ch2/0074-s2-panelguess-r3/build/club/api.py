"""The HTTP interface: routing, permissions and start-up."""

import json
import logging
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, clock, config, db, mail, members, trips
from .core import ApiError, App

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who=MEMBER):
    def register(handler):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d+)") + "$"),
                       who, handler))
        return handler
    return register


class Request:
    def __init__(self, user, session, data, query):
        self.user, self.session, self.data, self.query = user, session, data, query


@route("GET", "/health", ANYONE)
def health(app, request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(app, request):
    members.request_login(app, request.data.get("email"))
    return 200, {"message": "If that address belongs to a member, a link is on its way."}


@route("POST", "/login", ANYONE)
def login(app, request):
    return 200, members.login(app, request.data.get("token"))


@route("POST", "/logout")
def logout(app, request):
    members.logout(app, request.session)
    return 200, {}


@route("POST", "/logout/everywhere")
def logout_everywhere(app, request):
    members.logout_everywhere(app, request.user)
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(app, request):
    rows = app.all("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")
    return 200, {"members": [members.public(row) for row in rows]}


@route("POST", "/members", ORGANISER)
def add_member(app, request):
    return 201, {"id": members.add(app, request.user, request.data)}


@route("PATCH", "/members/{id}", ORGANISER)
def change_member(app, request, member_id):
    members.update(app, request.user, member_id, request.data)
    return 200, members.public(members.get(app, member_id))


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(app, request, member_id):
    members.remove(app, request.user, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(app, request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(app, request.user, past)}


@route("POST", "/trips", ORGANISER)
def create_trip(app, request):
    return 201, {"id": trips.create(app, request.user, request.data)}


@route("GET", "/trips/{id}")
def show_trip(app, request, trip_id):
    return 200, trips.view(app, request.user, trips.get(app, trip_id), full=True)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(app, request, trip_id):
    trips.update(app, request.user, trip_id, request.data)
    return 200, trips.view(app, request.user, trips.get(app, trip_id), full=True)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(app, request, trip_id):
    trips.cancel(app, request.user, trip_id)
    return 200, {}


def _subject(app, request):
    """The member a booking call is about: yourself, or anyone for an organiser."""
    member_id = request.data.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == request.user["id"]):
        return request.user
    if not request.user["organiser"]:
        raise ApiError(403, "only organisers can act for someone else")
    return members.get(app, member_id)


@route("POST", "/trips/{id}/signup")
def signup(app, request, trip_id):
    member = _subject(app, request)
    return 200, bookings.signup(app, request.user, member, trips.get(app, trip_id),
                                request.data.get("guest_name"))


@route("POST", "/trips/{id}/dropout")
def dropout(app, request, trip_id):
    member = _subject(app, request)
    return 200, bookings.dropout(app, request.user, member, trips.get(app, trip_id))


@route("POST", "/trips/{id}/accept")
def accept(app, request, trip_id):
    member = _subject(app, request)
    return 200, bookings.accept(app, request.user, member, trips.get(app, trip_id))


@route("GET", "/log", ORGANISER)
def history(app, request):
    rows = app.all(
        "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log l LEFT JOIN members a ON a.id = l.actor_id"
        " LEFT JOIN members m ON m.id = l.member_id"
        " LEFT JOIN trips t ON t.id = l.trip_id ORDER BY l.id")
    return 200, {"log": [{
        "at": clock.to_iso(r["at"]), "at_local": app.clock.local_short(r["at"]),
        "actor_id": r["actor_id"], "actor_name": r["actor_name"], "action": r["action"],
        "trip_id": r["trip_id"], "trip_title": r["trip_title"],
        "member_id": r["member_id"], "member_name": r["member_name"],
        "details": json.loads(r["details"]),
    } for r in rows]}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(app, request):
    return 200, {"failures": app.mailer.failures()}


def handle(app, method, target, authorization, body):
    """Run one request and return (status, reply)."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    matches = [(m, pattern.match(path), who, fn) for m, pattern, who, fn in ROUTES]
    matches = [x for x in matches if x[1]]
    if not matches:
        raise ApiError(404, "no such address")
    found = next((x for x in matches if x[0] == method), None)
    if found is None:
        raise ApiError(405, "that method is not allowed here")
    _, match, who, handler = found
    if handler is health:
        return health(app, None)

    data = {}
    if body.strip():
        try:
            data = json.loads(body)
        except (ValueError, RecursionError):
            raise ApiError(400, "the body is not valid JSON")
        if not isinstance(data, dict):
            raise ApiError(400, "the body must be a JSON object")

    # Catch up with the clock first, and keep that even if the call is refused.
    with app.transaction():
        bookings.do_timed_work(app)
    with app.transaction():
        session, user = "", None
        if who != ANYONE:
            scheme, _, session = (authorization or "").partition(" ")
            if scheme.lower() != "bearer":
                raise ApiError(401, "please log in")
            session = session.strip()
            user = members.authenticate(app, session)
            if who == ORGANISER and not user["organiser"]:
                raise ApiError(403, "only organisers can do that")
        request = Request(user, session, data, parse_qs(url.query))
        reply = handler(app, request, *(int(g) for g in match.groups()))
        if method != "GET":
            bookings.do_timed_work(app)
    return reply


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _serve(self):
            try:
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    raise ApiError(400, "bad Content-Length")
                if not 0 <= length <= MAX_BODY:
                    raise ApiError(413, "the request is too large")
                body = self.rfile.read(length)
                status, reply = handle(app, self.command, self.path,
                                       self.headers.get("Authorization"), body)
                if self.command != "GET":
                    app.mailer.nudge()
            except ApiError as error:
                status, reply = error.status, {"error": error.message}
            except Exception:
                logging.exception("error handling %s %s", self.command,
                                  urlsplit(self.path).path)
                status, reply = 500, {"error": "something went wrong on the server"}
            self._reply(status, reply)

        def _reply(self, status, reply):
            payload = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

        def send_error(self, code, message=None, explain=None):
            self._reply(code, {"error": message or "bad request"})

        def log_message(self, *args):
            pass  # request lines are not worth keeping

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def timed_loop(app, stop):
    while not stop.wait(0.5):
        try:
            with app.transaction():
                bookings.do_timed_work(app)
            app.mailer.nudge()
        except Exception:
            logging.exception("timed work failed")


def build_app(data_dir, organiser_email, sender_name="outbox"):
    os.makedirs(data_dir, exist_ok=True)
    settings = config.load(data_dir)
    sender = mail.make_sender(sender_name, data_dir)
    app = App(settings, clock.Clock(data_dir, settings["timezone"]), db.connect(data_dir),
              lambda a: mail.Mailer(a, sender))
    with app.transaction():
        if not app.one("SELECT 1 FROM members LIMIT 1"):
            if not organiser_email:
                raise config.ConfigError("set ORGANISER_EMAIL for the first start")
            members.bootstrap(app, organiser_email)
    return app


def log_errors_to(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(os.path.join(data_dir, "errors.log")),
                  logging.StreamHandler()])


def serve():
    try:
        port = int(os.environ["PORT"])
        log_errors_to(os.environ["DATA_DIR"])
        app = build_app(os.environ["DATA_DIR"],
                        os.environ.get("ORGANISER_EMAIL", "").strip(),
                        os.environ.get("MAIL_SENDER", "outbox").strip())
    except KeyError as error:
        print(f"set the {error.args[0]} environment variable", file=sys.stderr)
        return 2
    except (config.ConfigError, ApiError, ValueError, ImportError, AttributeError) as error:
        logging.error("cannot start: %s", error)
        print(f"cannot start: {error}", file=sys.stderr)
        return 2

    try:
        server = Server(("127.0.0.1", port), make_handler(app))
    except (OSError, OverflowError) as error:
        logging.error("cannot listen on port %s: %s", port, error)
        return 2
    stop = threading.Event()
    threading.Thread(target=timed_loop, args=(app, stop), daemon=True).start()
    threading.Thread(target=app.mailer.run_forever, args=(stop,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
    return 0
