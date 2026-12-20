"""JSON over HTTP: the routes, who may call them, and turning refusals into replies."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, trips
from .clock import format_utc
from .fields import Refused, invalid

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = range(3)
ROUTES = []


def route(method, path, who=MEMBER):
    def register(handler):
        pattern = re.compile(path.replace("{id}", r"(\d{1,12})"))
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


class Request:
    def __init__(self, app, body, query, session, member):
        self.app, self.body, self.query = app, body, query
        self.session, self.member = session, member

    def subject(self):
        """The member a booking is for: the caller, or whoever an organiser names."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.member["id"]:
            return self.member
        if not self.member["organiser"]:
            raise Refused(403, "organisers_only", "Only organisers can do that for someone else.")
        return members.find(self.app, member_id)


# Each handler returns a reply body, or (status, body).

@route("GET", "/health", ANYONE)
def health(request):
    return {}


@route("POST", "/login/request", ANYONE)
def login_request(request):
    auth.request_link(request.app, request.body.get("email"))
    return {}


@route("POST", "/login", ANYONE)
def login(request):
    return auth.log_in(request.app, request.body.get("token"))


@route("POST", "/logout")
def logout(request):
    auth.log_out(request.app, request.session)
    return {}


@route("POST", "/logout/all")
def logout_all(request):
    auth.log_out_everywhere(request.app, request.member["id"])
    return {}


@route("GET", "/members", ORGANISER)
def list_members(request):
    return {"members": members.listing(request.app)}


@route("POST", "/members", ORGANISER)
def add_member(request):
    return 201, {"id": members.add(request.app, request.member, request.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def change_member(request, member_id):
    members.change(request.app, request.member, member_id, request.body)
    return {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(request, member_id):
    members.remove(request.app, request.member, member_id)
    return {}


@route("GET", "/me/trips")
def my_trips(request):
    return {"trips": trips.mine(request.app, request.member)}


@route("GET", "/trips")
def list_trips(request):
    past = request.query.get("past") == ["true"]
    return {"trips": trips.listing(request.app, request.member, past)}


@route("POST", "/trips", ORGANISER)
def create_trip(request):
    return 201, {"id": trips.create(request.app, request.member, request.body)}


@route("GET", "/trips/{id}")
def show_trip(request, trip_id):
    return trips.detail(request.app, request.member, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(request, trip_id):
    trips.change(request.app, request.member, trip_id, request.body)
    return {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(request, trip_id):
    trips.cancel(request.app, request.member, trip_id)
    return {}


@route("POST", "/trips/{id}/reopen", ORGANISER)
def reopen_trip(request, trip_id):
    trips.reopen(request.app, request.member, trip_id)
    return {}


@route("POST", "/trips/{id}/copy", ORGANISER)
def copy_trip(request, trip_id):
    return 201, {"id": trips.copy(request.app, request.member, trip_id, request.body)}


@route("POST", "/trips/{id}/signup")
def sign_up(request, trip_id):
    return bookings.sign_up(request.app, request.member, request.subject(), trip_id,
                            request.body.get("guest_name"))


@route("POST", "/trips/{id}/dropout")
def drop_out(request, trip_id):
    return bookings.drop_out(request.app, request.member, request.subject(), trip_id)


@route("POST", "/trips/{id}/accept")
def accept(request, trip_id):
    return bookings.accept(request.app, request.member, request.subject(), trip_id)


@route("DELETE", "/trips/{id}/guest")
def remove_guest(request, trip_id):
    return bookings.remove_guest(request.app, request.member, request.subject(), trip_id)


@route("GET", "/stats", ORGANISER)
def stats(request):
    return trips.stats(request.app)


@route("GET", "/log", ORGANISER)
def history(request):
    return {"log": [
        {"at": format_utc(row["at"]), "by": row["by_email"], "action": row["action"],
         "member": row["member_email"], "trip_id": row["trip_id"]}
        for row in request.app.db.all("SELECT * FROM log ORDER BY id")]}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(request):
    rows = request.app.db.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
    return {"failures": [
        {"id": row["id"], "to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
         "first_failed_at": format_utc(row["first_failed_at"]),
         "last_tried_at": format_utc(row["last_tried_at"]), "attempts": row["attempts"],
         "error": row["error"], "retrying": bool(row["retrying"])}
        for row in rows]}


def dispatch(app, method, target, headers, raw_body):
    """Run one call inside a transaction, so a refused call changes nothing."""
    url = urlsplit(target)
    matches = [(verb, pattern.fullmatch(url.path), who, handler)
               for verb, pattern, who, handler in ROUTES]
    matches = [item for item in matches if item[1]]
    if not matches:
        raise Refused(404, "not_found", "There is nothing at that address.")
    for verb, match, who, handler in matches:
        if verb == method:
            break
    else:
        raise Refused(405, "wrong_method", "That cannot be done at this address.")

    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
        json.dumps(body, ensure_ascii=False).encode("utf-8")  # no unpaired surrogates
    except (ValueError, RecursionError):
        raise invalid("The request body is not valid JSON.")
    if not isinstance(body, dict):
        raise invalid("The request body must be a JSON object.")

    scheme, _, session = headers.get("Authorization", "").partition(" ")
    session = session.strip() if scheme.lower() == "bearer" else ""
    with app.db.transaction():
        member = None
        if who != ANYONE:
            member = auth.member_for(app, session)
            if who == ORGANISER and not member["organiser"]:
                raise Refused(403, "organisers_only", "Only organisers can do that.")
        request = Request(app, body, parse_qs(url.query), session, member)
        result = handler(request, *(int(group) for group in match.groups()))
    return result if isinstance(result, tuple) else (200, result)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _handle(self):
        try:
            length = self.headers.get("Content-Length", "0")
            if not (length.isascii() and length.isdigit()) or int(length) > MAX_BODY:
                raise Refused(413, "too_large", "The request is too large.")
            status, reply = dispatch(self.server.app, self.command, self.path, self.headers,
                                     self.rfile.read(int(length)))
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.code, "message": refusal.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
        else:
            try:
                self.server.app.mail.after_request()
            except Exception:
                logging.exception("Mail delivery failed")  # The action itself has been done.
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _reply(self, status, reply):
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """The standard library's own refusals, as JSON like the rest."""
        self._reply(code, {"error": "bad_request", "message": message or "Bad request."})

    def log_message(self, format, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True


def make_server(app, port):
    server = Server(("127.0.0.1", port), Handler)
    server.app = app
    return server
