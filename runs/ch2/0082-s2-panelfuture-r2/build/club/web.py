"""The HTTP side: routes, who may call them, and JSON in and out."""
import json
import logging
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, history, mail, members, portability, trips
from .app import App
from .errors import Refused

MAX_BODY = 64 * 1024
# A login request always takes this long, so timing does not show who is a member.
LOGIN_REQUEST_SECONDS = 0.25


class Call:
    """One request, as the route functions see it."""

    def __init__(self, app, conn, body, query, ids, member, session):
        self.app, self.conn, self.body, self.query = app, conn, body, query
        self.ids, self.member, self.session = ids, member, session

    @property
    def id(self):
        return self.ids[0]

    def subject(self):
        """Who a booking call is about: the caller, or member_id for organisers."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.member["id"]:
            return self.member
        if not self.member["organiser"]:
            raise Refused("Only an organiser can do that for someone else.", 403)
        return members.get_active(self.conn, member_id)

    def guest_name(self):
        value = self.body.get("guest_name")
        return None if value is None else members.clean_line(value, "Guest name")


def health(call):
    return {"ok": True}


def login_request(call):
    auth.request_link(call.app, call.conn, call.body.get("email"))
    return {"message": "If that address belongs to a member, a login link is on its way."}


def login(call):
    return auth.log_in(call.app, call.conn, call.body.get("token"))


def logout(call):
    auth.log_out(call.conn, call.session)
    return {}


def logout_everywhere(call):
    auth.log_out_everywhere(call.conn, call.member["id"])
    return {}


def logout_member(call):
    member = members.get(call.conn, call.id)
    auth.log_out_everywhere(call.conn, member["id"])
    history.record(call.app, call.conn, "signed_out_everywhere", call.member,
                   member_id=member["id"])
    return {}


def list_members(call):
    return {"members": members.listing(call.conn)}


def add_member(call):
    return 201, {"id": members.add(call.app, call.conn, call.member, call.body)}


def update_member(call):
    members.update(call.app, call.conn, call.member, call.id, call.body)
    return {}


def remove_member(call):
    members.remove(call.app, call.conn, call.member, call.id)
    return {}


def list_trips(call):
    past = call.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return {"trips": trips.listing(call.app, call.conn, call.member, past)}


def create_trip(call):
    return 201, {"id": trips.create(call.app, call.conn, call.member, call.body)}


def show_trip(call):
    return trips.detail(call.app, call.conn, call.member, call.id)


def update_trip(call):
    trips.update(call.app, call.conn, call.member, call.id, call.body)
    return {}


def cancel_trip(call):
    trips.cancel(call.app, call.conn, call.member, call.id, call.body)
    return {}


def _booking_args(call):
    return call.app, call.conn, trips.get(call.conn, call.id), call.subject(), call.member


def signup(call):
    return bookings.sign_up(*_booking_args(call), guest_name=call.guest_name())


def remove_guest(call):
    return bookings.remove_guest(*_booking_args(call), guest_name=call.guest_name())


def dropout(call):
    bookings.drop_out(*_booking_args(call))
    return {}


def accept(call):
    return bookings.accept(*_booking_args(call))


def read_log(call):
    return {"log": history.entries(call.app, call.conn)}


def mail_failures(call):
    return {"failures": mail.failures(call.app, call.conn)}


def export(call):
    history.record(call.app, call.conn, "exported", call.member)
    return portability.export(call.app, call.conn)


PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
ROUTES = [
    ("GET", r"/health", PUBLIC, health),
    ("POST", r"/login/request", PUBLIC, login_request),
    ("POST", r"/login", PUBLIC, login),
    ("POST", r"/logout", MEMBER, logout),
    ("POST", r"/logout/everywhere", MEMBER, logout_everywhere),
    ("GET", r"/members", ORGANISER, list_members),
    ("POST", r"/members", ORGANISER, add_member),
    ("PATCH", r"/members/(\d+)", ORGANISER, update_member),
    ("DELETE", r"/members/(\d+)", ORGANISER, remove_member),
    ("POST", r"/members/(\d+)/logout", ORGANISER, logout_member),
    ("GET", r"/trips", MEMBER, list_trips),
    ("POST", r"/trips", ORGANISER, create_trip),
    ("GET", r"/trips/(\d+)", MEMBER, show_trip),
    ("PATCH", r"/trips/(\d+)", ORGANISER, update_trip),
    ("POST", r"/trips/(\d+)/cancel", ORGANISER, cancel_trip),
    ("POST", r"/trips/(\d+)/signup", MEMBER, signup),
    ("POST", r"/trips/(\d+)/remove-guest", MEMBER, remove_guest),
    ("POST", r"/trips/(\d+)/dropout", MEMBER, dropout),
    ("POST", r"/trips/(\d+)/accept", MEMBER, accept),
    ("GET", r"/log", ORGANISER, read_log),
    ("GET", r"/mail/failures", ORGANISER, mail_failures),
    ("GET", r"/export", ORGANISER, export),
]


def find_route(method, path):
    path_exists = False
    for verb, pattern, access, function in ROUTES:
        match = re.fullmatch(pattern, path)
        if match:
            path_exists = True
            if verb == method:
                return access, function, [int(group) for group in match.groups()]
    if path_exists:
        raise Refused("That cannot be done here.", 405)
    raise Refused("There is nothing at that address.", 404)


class Handler(BaseHTTPRequestHandler):
    app = None  # set by main()
    timeout = 30  # seconds, so a stalled client cannot hold a thread for ever

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refused("The request body is too large or its length is wrong.", 413)
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
            # Refuse text that cannot be stored, such as half a surrogate pair.
            json.dumps(body, ensure_ascii=False).encode("utf-8")
        except (ValueError, RecursionError):
            raise Refused("The request body is not valid JSON.", 400)
        if not isinstance(body, dict):
            raise Refused("The request body must be a JSON object.", 400)
        return body

    def _handle(self):
        started = time.monotonic()
        function = None
        try:
            url = urlsplit(self.path)
            access, function, ids = find_route(self.command, url.path)
            body = self._body()
            scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            with self.app.db.transaction() as conn:
                member = None
                if access != PUBLIC:
                    member = auth.member_for(self.app, conn, session)
                    if access == ORGANISER and not member["organiser"]:
                        raise Refused("Only organisers can do that.", 403)
                result = function(Call(self.app, conn, body, parse_qs(url.query), ids,
                                       member, session))
            status, reply = result if isinstance(result, tuple) else (200, result)
            if self.command != "GET":
                self.app.worker.flush(0.2 if function is login_request else 1.0)
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
        except Exception:
            logging.exception("Error handling %s %s", self.command, self.path.split("?")[0])
            status, reply = 500, {"error": "Something went wrong on the server."}
        if function is login_request:
            time.sleep(max(0, started + LOGIN_REQUEST_SECONDS - time.monotonic()))
        self._reply(status, reply, function is export and status == 200)

    def _reply(self, status, reply, as_file):
        data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if as_file:
            self.send_header("Content-Disposition", 'attachment; filename="club-export.json"')
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        pass  # only errors are worth the screen


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL")
               if not os.environ.get(name, "").strip()]
    if missing:
        sys.exit("Set these before starting: " + ", ".join(missing))
    try:
        organiser = members.clean_line(os.environ["ORGANISER_EMAIL"], "ORGANISER_EMAIL")
        if "@" not in organiser:
            raise ValueError("ORGANISER_EMAIL is not an email address")
        app = App(os.environ["DATA_DIR"], organiser, os.environ.get("IMPORT_FILE"))
        Handler.app = app
        server = ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler)
    except Exception as error:
        sys.exit(f"Cannot start: {error}")
    app.worker.start()
    logging.info("Listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
