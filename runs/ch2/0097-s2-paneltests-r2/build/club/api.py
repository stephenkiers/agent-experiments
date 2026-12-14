"""The HTTP interface: routes, request parsing and who may call what."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from . import bookings, mail, members, trips
from .operation import Refused

MAX_BODY = 64 * 1024
ROUTES = []


def route(method, path, who="member"):
    """`who`: "anyone", "member" (logged in) or "organiser"."""
    def register(function):
        pattern = re.compile("^" + path.replace("{id}", r"(\d{1,12})") + "$")
        ROUTES.append((method, pattern, who, function))
        return function
    return register


class Request:
    def __init__(self, body, query, session):
        self.body, self.query, self.session = body, query, session
        self.user = None

    def subject(self, op):
        """The member the call is about: the caller, or for an organiser anyone by member_id."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user
        if not self.user["organiser"]:
            raise Refused("Only organisers can do that for someone else", 403)
        return members.active_member(op, member_id)

    def flag(self, name):
        return self.query.get(name, [""])[0] in ("1", "true")


@route("GET", "/health", "anyone")
def health(op, request):
    return {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(op, request):
    members.request_link(op, request.body.get("email"))
    return {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", "anyone")
def login(op, request):
    return members.log_in(op, request.body.get("token"))


@route("POST", "/logout")
def logout(op, request):
    members.log_out(op, request.session)
    return {}


@route("POST", "/logout/all")
def logout_all(op, request):
    members.sign_out_everywhere(op, request.user["id"])
    return {}


@route("GET", "/members", "organiser")
def list_members(op, request):
    return {"members": members.listing(op, request.flag("removed"))}


@route("POST", "/members", "organiser")
def add_member(op, request):
    return 201, {"id": members.add(op, request.user, request.body)}


@route("PATCH", "/members/{id}", "organiser")
def update_member(op, request, member_id):
    members.update(op, request.user, member_id, request.body)
    return {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(op, request, member_id):
    members.remove(op, request.user, member_id)
    return {}


@route("POST", "/members/{id}/logout", "organiser")
def log_member_out(op, request, member_id):
    members.active_member(op, member_id)
    members.sign_out_everywhere(op, member_id)
    op.record(request.user, "member_logged_out", member_id=member_id)
    return {}


@route("GET", "/trips")
def list_trips(op, request):
    return {"trips": trips.listing(op, request.user, request.flag("past"))}


@route("POST", "/trips", "organiser")
def create_trip(op, request):
    return 201, {"id": trips.create(op, request.user, request.body)}


@route("GET", "/trips/{id}")
def get_trip(op, request, trip_id):
    return trips.detail(op, request.user, trip_id)


@route("PATCH", "/trips/{id}", "organiser")
def edit_trip(op, request, trip_id):
    trips.edit(op, request.user, trip_id, request.body)
    return {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(op, request, trip_id):
    trips.cancel(op, request.user, trip_id, request.body.get("reason"))
    return {}


@route("POST", "/trips/{id}/signup")
def sign_up(op, request, trip_id):
    guest = request.body.get("guest_name")
    if guest is not None:
        if not isinstance(guest, str) or not guest.strip() or len(guest) > 100:
            raise Refused("guest_name must be the guest's name", 400)
        guest = " ".join(guest.split())
    return bookings.sign_up(op, request.user, request.subject(op), trip_id, guest)


@route("POST", "/trips/{id}/dropout")
def drop_out(op, request, trip_id):
    guest_only = request.body.get("guest_only", False)
    if not isinstance(guest_only, bool):
        raise Refused("guest_only must be true or false", 400)
    bookings.drop_out(op, request.user, request.subject(op), trip_id, guest_only)
    return {}


@route("POST", "/trips/{id}/accept")
def accept(op, request, trip_id):
    return bookings.accept(op, request.user, request.subject(op), trip_id)


@route("GET", "/log", "organiser")
def history(op, request):
    rows = op.db.all(
        "SELECT log.*, a.name AS actor_name, m.name AS member_name, trips.title AS trip_title "
        "FROM log LEFT JOIN members a ON a.id = actor_id "
        "LEFT JOIN members m ON m.id = member_id "
        "LEFT JOIN trips ON trips.id = trip_id ORDER BY log.id")
    return {"log": [dict(row) for row in rows]}


@route("GET", "/mail/failures", "organiser")
def mail_failures(op, request):
    return {"failures": mail.failures(op.db)}


def dispatch(app, method, target, headers, raw_body):
    """Return (status, reply)."""
    url = urlsplit(target)
    matches = [(m, pattern.match(url.path), who, function)
               for m, pattern, who, function in ROUTES if pattern.match(url.path)]
    if not matches:
        return 404, {"error": "Not found"}
    found = next((x for x in matches if x[0] == method), None)
    if found is None:
        return 405, {"error": "Method not allowed"}
    _, match, who, function = found
    if function is health:
        return 200, {"ok": True}

    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        return 400, {"error": "The request body must be a JSON object"}
    scheme, _, session = headers.get("Authorization", "").partition(" ")
    request = Request(body, parse_qs(url.query), session.strip() if scheme == "Bearer" else "")

    def work(op):
        if who != "anyone":
            request.user = members.authenticate(op, request.session)
            if who == "organiser" and not request.user["organiser"]:
                raise Refused("Only organisers can do that", 403)
        return function(op, request, *(int(g) for g in match.groups()))

    try:
        result = app.run(work)
    except Refused as refusal:
        return refusal.status, {"error": str(refusal)}
    except UnicodeError:
        return 400, {"error": "The request contains text that is not valid"}
    except Exception:
        logging.exception("%s %s failed", method, url.path)
        return 500, {"error": "Something went wrong on the server"}
    return result if isinstance(result, tuple) else (200, result)


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def handle_method(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                status, reply = 413, {"error": "The request body is too large or has no length"}
                self.close_connection = True
            else:
                status, reply = dispatch(app, self.command, self.path, self.headers,
                                         self.rfile.read(length))
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_method

        def log_message(self, format, *args):
            pass

    return Handler
