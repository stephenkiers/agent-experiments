"""The JSON-over-HTTP interface: what can be called, by whom, and nothing else."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, mail, members, trips
from .clock import iso
from .errors import Refused

log = logging.getLogger("club")

MAX_BODY = 64 * 1024
PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
ROUTES = []


def route(method, path, who):
    def register(function):
        pattern = re.compile(path.replace("{id}", r"(\d{1,15})"))
        ROUTES.append((method, pattern, who, function))
        return function
    return register


class Request:
    def __init__(self, data, query, session):
        self.data = data
        self.query = query
        self.session = session
        self.user = None


@route("GET", "/health", PUBLIC)
def health(tx, request):
    return {}


@route("POST", "/login/request", PUBLIC)
def login_request(tx, request):
    auth.request_link(tx, request.data.get("email"))
    return {}


@route("POST", "/login", PUBLIC)
def login(tx, request):
    return auth.log_in(tx, request.data.get("token"))


@route("POST", "/logout", MEMBER)
def logout(tx, request):
    auth.log_out(tx, request.session)
    return {}


@route("POST", "/logout/all", MEMBER)
def logout_all(tx, request):
    auth.log_out_everywhere(tx, request.user["id"])
    return {}


@route("GET", "/members", ORGANISER)
def list_members(tx, request):
    return {"members": members.listing(tx)}


@route("POST", "/members", ORGANISER)
def add_member(tx, request):
    return 201, {"id": members.add(tx, request.user, request.data)}


@route("PATCH", "/members/{id}", ORGANISER)
def update_member(tx, request, member_id):
    return members.update(tx, request.user, member_id, request.data)


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(tx, request, member_id):
    members.remove(tx, request.user, member_id)
    return {}


@route("POST", "/members/{id}/erase", ORGANISER)
def erase_member(tx, request, member_id):
    members.erase(tx, request.user, member_id)
    return {}


@route("GET", "/trips", MEMBER)
def list_trips(tx, request):
    past = request.query.get("past") == ["true"]
    return {"trips": trips.listing(tx, request.user, include_past=past)}


@route("POST", "/trips", ORGANISER)
def create_trip(tx, request):
    return 201, {"id": trips.create(tx, request.user, request.data)}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(tx, request, trip_id):
    bookings.settle(tx, trip_id)
    return trips.view(tx, request.user, trip_id, detail=True)


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(tx, request, trip_id):
    trips.update(tx, request.user, trip_id, request.data)
    return trips.view(tx, request.user, trip_id, detail=True)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(tx, request, trip_id):
    trips.cancel(tx, request.user, trip_id, request.data)
    return trips.view(tx, request.user, trip_id, detail=True)


def _subject_of(tx, request):
    """Whose booking this is: your own, or for organisers anyone's via member_id."""
    member_id = request.data.get("member_id")
    if member_id is None or member_id == request.user["id"]:
        return request.user["id"]
    if not request.user["organiser"]:
        raise Refused(403, "Only organisers can change someone else's booking.")
    if type(member_id) is not int or not 0 < member_id < 10 ** 15:
        raise Refused(400, "Please give the member_id as a number.")
    if not members.get(tx, member_id)["active"]:
        raise Refused(409, "That person is no longer a member.")
    return member_id


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(tx, request, trip_id):
    return bookings.sign_up(tx, trip_id, _subject_of(tx, request), request.user["id"],
                            request.data.get("guest_name"))


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(tx, request, trip_id):
    return bookings.drop_out(tx, trip_id, _subject_of(tx, request), request.user["id"])


@route("DELETE", "/trips/{id}/guest", MEMBER)
def remove_guest(tx, request, trip_id):
    return bookings.remove_guest(tx, trip_id, _subject_of(tx, request), request.user["id"])


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(tx, request, trip_id):
    return bookings.accept(tx, trip_id, _subject_of(tx, request), request.user["id"])


@route("GET", "/log", ORGANISER)
def history(tx, request):
    rows = tx.all(
        "SELECT l.*, a.email AS actor_email, a.name AS actor_name,"
        " m.email AS member_email, m.name AS member_name FROM log l"
        " JOIN members a ON a.id = l.actor_id LEFT JOIN members m ON m.id = l.member_id"
        " ORDER BY l.id")
    # An erased person has no address left, only the stand-in name.
    return {"log": [{
        "at": iso(row["at"]),
        "by": row["actor_email"] or row["actor_name"],
        "action": row["action"],
        "member": row["member_email"] or row["member_name"],
        "trip_id": row["trip_id"],
    } for row in rows]}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(tx, request):
    return {"failures": [{
        "id": row["id"], "to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
        "first_failed_at": iso(row["first_failed_at"]), "attempts": row["attempts"],
        "last_error": row["last_error"], "retrying": bool(row["retrying"]),
    } for row in mail.failures(tx)]}


class Handler(BaseHTTPRequestHandler):
    club = None  # set by make_server
    timeout = 30

    def log_message(self, format, *args):
        pass  # problems go to errors.log

    def _handle(self):
        try:
            status, body = self._answer()
        except Refused as refusal:
            status, body = refusal.status, {"message": refusal.message}
        except Exception:
            log.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, body = 500, {"message": "Sorry, something went wrong. Please try again."}
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            raw = self.rfile.read(length)
            data = json.loads(raw) if raw.strip() else {}
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, RecursionError):
            raise Refused(400, "Sorry, we couldn't understand that request.") from None
        return data

    def _answer(self):
        url = urlsplit(self.path)
        data = self._body()
        for method, pattern, who, function in ROUTES:
            match = pattern.fullmatch(url.path)
            if method == self.command and match:
                break
        else:
            raise Refused(404, "Sorry, there is nothing at that address.")

        scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
        request = Request(data, parse_qs(url.query), session.strip() if scheme == "Bearer" else "")
        with self.club.transaction() as tx:
            if who != PUBLIC:
                request.user = auth.signed_in(tx, request.session)
                if who == ORGANISER and not request.user["organiser"]:
                    raise Refused(403, "Only organisers can do that.")
            result = function(tx, request, *map(int, match.groups()))
        if self.command != "GET":
            self.club.postman.deliver_soon()
        return result if isinstance(result, tuple) else (200, result)


def make_server(club, port):
    handler = type("ClubHandler", (Handler,), {"club": club})
    return ThreadingHTTPServer(("127.0.0.1", port), handler)
