"""The HTTP interface: routes, who may call them, and JSON in and out."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, transfer, trips, validate
from .errors import Refused

MAX_BODY = 1_000_000
ROUTES = []


def route(method, pattern, who="member"):
    """who: 'anyone' (no login), 'member' (any logged-in person) or 'organiser'."""
    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,12})"))
        ROUTES.append((method, regex, who, handler))
        return handler
    return register


class Request:
    def __init__(self, service, headers, body, query):
        self.club = service.club
        self.auth = service.auth
        self.headers = headers
        self.body = body
        self.query = query
        self.me = None

    def subject(self):
        """The member a booking call is about: the caller, unless an organiser names another."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.me["id"]:
            return self.me
        if not self.me["organiser"]:
            raise Refused("not_allowed", "Only an organiser can do that for someone else.")
        member = self.club.member(validate.number(member_id, "member_id"))
        if not member["active"]:
            raise Refused("not_found", "That person is no longer a member.")
        return member


@route("GET", "/health", "anyone")
def health(r):
    return {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(r):
    r.auth.request_link(r.body.get("email"))
    return {}


@route("POST", "/login", "anyone")
def login(r):
    return r.auth.log_in(r.body.get("token"))


@route("POST", "/logout")
def logout(r):
    r.auth.log_out(r.headers, r.me, everywhere=False)
    return {}


@route("POST", "/logout/all")
def logout_all(r):
    r.auth.log_out(r.headers, r.me, everywhere=True)
    return {}


@route("GET", "/members/me")
def my_details(r):
    return members.public(r.me)


@route("PATCH", "/members/me")
def change_my_details(r):
    if set(r.body) - {"name", "phone"}:
        raise Refused("not_allowed", "You can change only your name and phone number. "
                                     "Ask an organiser about anything else.")
    members.change(r.club, r.me, r.me["id"], r.body)
    return {}


@route("GET", "/members", "organiser")
def list_members(r):
    return {"members": members.index(r.club)}


@route("POST", "/members", "organiser")
def add_member(r):
    return 201, {"id": members.add(r.club, r.me, r.body)}


@route("PATCH", "/members/{id}", "organiser")
def change_member(r, member_id):
    members.change(r.club, r.me, member_id, r.body)
    return {}


@route("DELETE", "/members/{id}", "organiser")
def switch_off_member(r, member_id):
    members.switch_off(r.club, r.me, member_id)
    return {}


@route("POST", "/members/{id}/erase", "organiser")
def erase_member(r, member_id):
    members.erase(r.club, r.me, member_id)
    return {}


@route("GET", "/trips")
def list_trips(r):
    include_past = r.query.get("past", ["false"])[0].lower() == "true"
    return {"trips": trips.index(r.club, r.me, include_past)}


@route("POST", "/trips", "organiser")
def create_trip(r):
    return 201, {"id": trips.create(r.club, r.me, r.body)}


@route("GET", "/trips/{id}")
def show_trip(r, trip_id):
    return trips.view(r.club, r.club.trip(trip_id), r.me)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(r, trip_id):
    trips.change(r.club, r.me, trip_id, r.body)
    return {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(r, trip_id):
    trips.cancel(r.club, r.me, trip_id)
    return {}


@route("POST", "/trips/{id}/signup")
def sign_up(r, trip_id):
    return bookings.sign_up(r.club, r.me, r.subject(), trip_id, r.body.get("guest_name"))


@route("POST", "/trips/{id}/dropout")
def drop_out(r, trip_id):
    return bookings.drop_out(r.club, r.me, r.subject(), trip_id)


@route("POST", "/trips/{id}/accept")
def accept(r, trip_id):
    return bookings.accept(r.club, r.me, r.subject(), trip_id)


@route("DELETE", "/trips/{id}/guest")
def remove_guest(r, trip_id):
    return bookings.remove_guest(r.club, r.me, r.subject(), trip_id)


@route("GET", "/log", "organiser")
def read_log(r):
    return {"log": transfer.log_entries(r.club)}


@route("GET", "/mail/failures", "organiser")
def mail_failures(r):
    return {"failures": transfer.failures(r.club)}


@route("GET", "/export", "organiser")
def export(r):
    return transfer.export(r.club)


class Service:
    def __init__(self, club, auth):
        self.club = club
        self.auth = auth

    def handle(self, method, target, headers, body):
        """Returns (status, reply). Each call is one transaction, one call at a time."""
        url = urlsplit(target)
        for route_method, regex, who, handler in ROUTES:
            match = regex.fullmatch(url.path)
            if match and method == route_method:
                break
        else:
            raise Refused("not_found", "There is nothing at that address.")
        request = Request(self, headers, body, parse_qs(url.query))
        with self.club.db.transaction():
            if who != "anyone":
                request.me = self.auth.identify(headers)
                if who == "organiser" and not request.me["organiser"]:
                    raise Refused("not_allowed", "Only organisers can do that.")
            result = handler(request, *(int(g) for g in match.groups()))
            if method != "GET":
                bookings.queue_due_reminders(self.club)
        if method != "GET":
            try:
                self.club.mailer.after_change()
            except Exception:
                logging.exception("Sending mail failed; it will be tried again")
        return result if isinstance(result, tuple) else (200, result)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 256  # many people may book at the same moment

    def __init__(self, address, service):
        super().__init__(address, Handler)
        self.service = service


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            raw = self.rfile.read(length)
            body = json.loads(raw) if raw.strip() else {}
            # Refuse text that cannot be stored, such as half of a surrogate pair.
            json.dumps(body, ensure_ascii=False).encode("utf-8")
        except (ValueError, RecursionError):
            raise validate.invalid("The request body must be JSON.") from None
        if not isinstance(body, dict):
            raise validate.invalid("The request body must be a JSON object.")
        return body

    def _serve(self):
        try:
            status, reply = self.server.service.handle(
                self.command, self.path, self.headers, self._body())
        except Refused as e:
            status, reply = e.status, {"error": e.code, "message": e.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
        payload = json.dumps(reply, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _serve

    def log_message(self, format, *args):
        pass  # request lines are not logged; errors are
