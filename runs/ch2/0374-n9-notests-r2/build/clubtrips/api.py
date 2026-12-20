"""The HTTP interface: which calls exist, who may make them, and their replies."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from .clock import iso
from .db import all_rows
from .errors import Refused, bad
from .trips import read_log

MAX_BODY = 100_000
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who):
    """Register a handler. `{id}` in the pattern is passed to it as a number."""
    regex = re.compile(pattern.replace("{id}", r"(\d{1,15})"))

    def register(function):
        ROUTES.append((method, regex, who, function))
        return function

    return register


class Request:
    def __init__(self, app, conn, body, query, session, user):
        self.app, self.conn, self.body = app, conn, body
        self.query, self.session, self.user = query, session, user

    def subject(self):
        """The member a booking call is about: oneself, or for organisers anyone."""
        member_id = self.body.get("member_id", self.user["id"])
        if type(member_id) is not int or not 0 < member_id < 2**62:
            raise bad("member_id must be a member's id.")
        if member_id != self.user["id"] and not self.user["organiser"]:
            raise Refused("not_allowed", "Only organisers can do that for someone else.")
        return self.app.members.get(self.conn, member_id, active_only=True)


@route("GET", "/health", ANYONE)
def health(r):
    return 200, {}


@route("POST", "/login/request", ANYONE)
def login_request(r):
    r.app.members.request_link(r.conn, r.body.get("email"))
    return 200, {}


@route("POST", "/login", ANYONE)
def login(r):
    return 200, r.app.members.log_in(r.conn, r.body.get("token"))


@route("POST", "/logout", MEMBER)
def logout(r):
    r.app.members.log_out(r.conn, r.session)
    return 200, {}


@route("POST", "/logout/all", MEMBER)
def logout_all(r):
    r.app.members.log_out_everywhere(r.conn, r.user["id"])
    return 200, {}


@route("GET", "/me", MEMBER)
def me(r):
    u = r.user
    return 200, {
        "member_id": u["id"], "name": u["name"], "email": u["email"], "phone": u["phone"],
        "organiser": bool(u["organiser"]),
    }


@route("GET", "/me/trips", MEMBER)
def my_trips(r):
    return 200, {"trips": r.app.trips.booked(r.conn, r.user)}


@route("GET", "/members", ORGANISER)
def list_members(r):
    return 200, {"members": r.app.members.listing(r.conn)}


@route("POST", "/members", ORGANISER)
def add_member(r):
    return 201, {"id": r.app.members.add(r.conn, r.user, r.body)}


@route("PATCH", "/members/{id}", MEMBER)
def change_member(r, member_id):
    r.app.members.change(r.conn, r.user, member_id, r.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(r, member_id):
    r.app.members.remove(r.conn, r.user, member_id)
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def erase_member(r, member_id):
    r.app.members.erase(r.conn, r.user, member_id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(r):
    past = r.query.get("past", [""])[0].lower() == "true"
    return 200, {"trips": r.app.trips.listing(r.conn, r.user, past)}


@route("POST", "/trips", ORGANISER)
def create_trip(r):
    return 201, {"id": r.app.trips.create(r.conn, r.user, r.body)}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(r, trip_id):
    return 200, r.app.trips.detail(r.conn, r.user, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(r, trip_id):
    r.app.trips.change(r.conn, r.user, trip_id, r.body)
    return 200, {}


@route("POST", "/trips/{id}/copy", ORGANISER)
def copy_trip(r, trip_id):
    return 201, {"id": r.app.trips.copy(r.conn, r.user, trip_id, r.body)}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(r, trip_id):
    r.app.trips.cancel(r.conn, r.user, trip_id, r.body.get("reason"))
    return 200, {}


@route("POST", "/trips/{id}/reopen", ORGANISER)
def reopen_trip(r, trip_id):
    r.app.trips.reopen(r.conn, r.user, trip_id)
    return 200, {}


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(r, trip_id):
    return 200, r.app.bookings.sign_up(
        r.conn, r.user, r.subject(), trip_id, r.body.get("guest_name")
    )


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(r, trip_id):
    guest_only = r.body.get("guest_only", False)
    if not isinstance(guest_only, bool):
        raise bad("guest_only must be true or false.")
    return 200, r.app.bookings.drop_out(r.conn, r.user, r.subject(), trip_id, guest_only)


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(r, trip_id):
    return 200, r.app.bookings.accept(r.conn, r.user, r.subject(), trip_id)


@route("GET", "/stats", ORGANISER)
def stats(r):
    return 200, r.app.trips.stats(r.conn)


@route("GET", "/log", ORGANISER)
def action_log(r):
    return 200, {"log": read_log(r.conn)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(r):
    rows = all_rows(r.conn, "SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
    return 200, {"failures": [
        {
            "to": m["recipient"], "subject": m["subject"], "kind": m["kind"],
            "attempts": m["attempts"], "first_failed_at": iso(m["first_failed_at"]),
            "last_error": m["last_error"], "retrying": m["next_attempt_at"] is not None,
        }
        for m in rows
    ]}


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30  # seconds; drops clients that stall

        def log_message(self, *args):
            pass  # request lines are not logged; errors are

        def _handle(self):
            try:
                status, reply = self._dispatch()
            except Refused as e:
                status, reply = e.status, {"error": e.code, "message": e.message}
            except Exception:
                logging.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
                status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= MAX_BODY:
                    raise ValueError
                raw = self.rfile.read(length)
                body = json.loads(raw) if raw.strip() else {}
                # Rejects unpaired surrogates, which cannot be stored or sent.
                json.dumps(body, ensure_ascii=False).encode("utf-8")
            except (ValueError, RecursionError):
                raise bad("The request body must be JSON.")
            if not isinstance(body, dict):
                raise bad("The request body must be a JSON object.")
            return body

        def _dispatch(self):
            url = urlsplit(self.path)
            body = self._body()
            for method, regex, who, function in ROUTES:
                match = regex.fullmatch(url.path)
                if method == self.command and match:
                    break
            else:
                raise Refused("not_found", "There is no such call.")

            header = self.headers.get("Authorization", "")
            session = header[7:].strip() if header.startswith("Bearer ") else ""
            with app.db.transaction() as conn:
                user = None
                if who != ANYONE:
                    user = app.members.for_session(conn, session)
                    if who == ORGANISER and not user["organiser"]:
                        raise Refused("not_allowed", "Only organisers can do that.")
                request = Request(app, conn, body, parse_qs(url.query), session, user)
                reply = function(request, *map(int, match.groups()))
                # So that, say, a late sign-up gets its reminder in the same breath.
                if self.command != "GET":
                    app.bookings.run_timed_work(conn)
            if self.command != "GET" and app.mail.immediate:
                try:
                    app.mail.deliver_due()
                except Exception:
                    # The change is saved; the background thread will try the mail again.
                    logging.exception("Could not deliver mail")
            return reply

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    return Handler
