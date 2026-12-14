"""HTTP: which call does what, and who may make it."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, clock, mail, members, transfer, trips
from .errors import BadInput, Forbidden, NotFound, Refused

MAX_BODY = 1_000_000

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who):
    def add(function):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,18})") + "$"),
                       who, function))
        return function
    return add


class Call:
    def __init__(self, app, db, me, body, query, ids):
        self.app, self.db, self.me, self.body, self.query = app, db, me, body, query
        self.id = ids[0] if ids else None

    def subject(self):
        """Who the call is about: oneself, or the member an organiser names."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.me["id"]:
            return self.me["id"]
        if not self.me["organiser"]:
            raise Forbidden("organisers_only", "Only an organiser can do that for someone else.")
        member = members.get(self.db, member_id)
        if not member["active"]:
            raise NotFound("no_member", "That person is no longer a member.")
        return member["id"]


@route("GET", "/health", ANYONE)
def health(call):
    return {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(call):
    return auth.request_link(call.app, call.db, call.body.get("email"))


@route("POST", "/login", ANYONE)
def login(call):
    return auth.log_in(call.app, call.db, call.body.get("token"))


@route("POST", "/logout", MEMBER)
def logout(call):
    auth.sign_out_everywhere(call.db, call.me["id"])
    call.app.record(call.db, call.me["id"], "signed_out", call.me["id"])
    return {}


@route("GET", "/members", ORGANISER)
def member_list(call):
    return {"members": members.listing(call.db)}


@route("POST", "/members", ORGANISER)
def member_add(call):
    return 201, {"id": members.add(call.app, call.db, call.me["id"], call.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def member_change(call):
    members.change(call.app, call.db, call.me["id"], call.id, call.body)
    return {}


@route("DELETE", "/members/{id}", ORGANISER)
def member_remove(call):
    members.deactivate(call.app, call.db, call.me["id"], call.id)
    return {}


@route("POST", "/members/{id}/erase", ORGANISER)
def member_erase(call):
    members.erase(call.app, call.db, call.me["id"], call.id)
    return {}


@route("POST", "/members/{id}/logout", ORGANISER)
def member_logout(call):
    member = members.get(call.db, call.id)
    auth.sign_out_everywhere(call.db, member["id"])
    call.app.record(call.db, call.me["id"], "signed_out", member["id"])
    return {}


@route("GET", "/trips", MEMBER)
def trip_list(call):
    past = call.query.get("past", [""])[0].lower() == "true"
    return {"trips": trips.listing(call.app, call.db, call.me, past)}


@route("POST", "/trips", ORGANISER)
def trip_create(call):
    return 201, {"id": trips.create(call.app, call.db, call.me["id"], call.body)}


@route("GET", "/trips/{id}", MEMBER)
def trip_show(call):
    return trips.detail(call.app, call.db, call.id, call.me)


@route("PATCH", "/trips/{id}", ORGANISER)
def trip_change(call):
    trips.change(call.app, call.db, call.me["id"], call.id, call.body)
    return {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def trip_cancel(call):
    trips.cancel(call.app, call.db, call.me["id"], call.id, call.body)
    return {}


@route("POST", "/trips/{id}/signup", MEMBER)
def signup(call):
    trip = trips.get(call.db, call.id)
    return bookings.sign_up(call.app, call.db, trip, call.subject(), call.me["id"], call.body)


@route("POST", "/trips/{id}/dropout", MEMBER)
def dropout(call):
    trip = trips.get(call.db, call.id)
    bookings.drop_out(call.app, call.db, trip, call.subject(), call.me["id"])
    return {}


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(call):
    trip = trips.get(call.db, call.id)
    return bookings.accept(call.app, call.db, trip, call.subject(), call.me["id"])


@route("GET", "/log", ORGANISER)
def history(call):
    rows = call.db.execute(
        "SELECT l.at, l.by_id, l.action, l.member_id, l.trip_id,"
        " COALESCE(a.email, a.name) AS by_email, COALESCE(m.email, m.name) AS member_email"
        " FROM log l LEFT JOIN members a ON a.id = l.by_id"
        " LEFT JOIN members m ON m.id = l.member_id ORDER BY l.id")
    return {"log": [{"at": clock.iso(r["at"]), "by": r["by_email"], "action": r["action"],
                     "member": r["member_email"], "trip_id": r["trip_id"]} for r in rows]}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(call):
    return {"failures": mail.failures(call.db)}


@route("GET", "/export", ORGANISER)
def export(call):
    return transfer.export(call.app, call.db)


def handle(app, method, target, authorization, read_body):
    """Returns (status, reply). Each call is one transaction."""
    raw = read_body()
    parts = urlsplit(target)
    for wanted, pattern, who, function in ROUTES:
        match = pattern.match(parts.path)
        if wanted == method and match:
            break
    else:
        raise NotFound("not_found", "There is nothing at that address.")
    with app.database.transaction() as db:
        me = None
        if who != ANYONE:
            me = auth.member_for(app, db, authorization)
            if who == ORGANISER and not me["organiser"]:
                raise Forbidden("organisers_only", "Only organisers can do that.")
        try:
            body = json.loads(raw) if raw.strip() else {}
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            raise BadInput("bad_json", "The request must be a JSON object.")
        ids = [int(value) for value in match.groups()]
        result = function(Call(app, db, me, body, parse_qs(parts.query), ids))
    return result if isinstance(result, tuple) else (200, result)


class Handler(BaseHTTPRequestHandler):
    server_version = "ClubSignups"
    timeout = 30  # don't let a stalled connection hold a thread for ever

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise BadInput("bad_length", "The request is too large or malformed.")
        return self.rfile.read(length)

    def _serve(self):
        app = self.server.app
        try:
            status, reply = handle(app, self.command, self.path,
                                   self.headers.get("Authorization"), self._read_body)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.code, "message": refusal.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
        if self.command != "GET":
            try:
                app.mailer.after_change()
            except Exception:
                logging.exception("Sending mail failed")  # the change still stands
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def log_message(self, *args):
        pass  # request lines aren't worth keeping; errors go to server.log


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port, app):
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
