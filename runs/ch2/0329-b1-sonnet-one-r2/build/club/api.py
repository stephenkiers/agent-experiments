"""The HTTP side: routes, who may call them, and JSON in and out."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, transfer, trips
from .errors import Refused, invalid

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
MAX_BODY = 64 * 1024
ROUTES = []


class Request:
    def __init__(self, app, headers, query, data, ids):
        self.app, self.headers, self.query, self.data, self.ids = app, headers, query, data, ids
        self.member = None      # the caller, once logged in

    def target(self):
        """Whose booking this is about: the caller's, or (organisers) member_id's."""
        member_id = self.data.get("member_id")
        if member_id is None or member_id == self.member["id"]:
            return self.member["id"]
        if not self.member["organiser"]:
            raise Refused("not_allowed", "Only organisers can do that for someone else.")
        if type(member_id) is not int or not 0 < member_id < 2 ** 62:
            raise invalid("member_id must be a member's id.")
        return member_id


def route(method, pattern, who):
    regex = re.compile("^" + pattern.replace("{id}", r"(\d{1,15})") + "$")

    def register(handler):
        ROUTES.append((method, regex, who, handler))
        return handler
    return register


@route("GET", "/health", ANYONE)
def health(request):
    return {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(request):
    auth.request_link(request.app, request.data)
    return {}


@route("POST", "/login", ANYONE)
def login(request):
    return auth.log_in(request.app, request.data)


@route("POST", "/logout", MEMBER)
def logout(request):
    auth.log_out(request.app, request.headers, request.member)
    return {}


@route("POST", "/logout/all", MEMBER)
def logout_all(request):
    auth.log_out(request.app, request.headers, request.member, everywhere=True)
    return {}


@route("GET", "/members", ORGANISER)
def member_list(request):
    return {"members": members.listing(request.app)}


@route("POST", "/members", ORGANISER)
def member_add(request):
    return 201, {"id": members.add(request.app, request.member, request.data)}


@route("GET", "/members/me", MEMBER)
def me(request):
    return members.profile(request.member)


@route("PATCH", "/members/me", MEMBER)
def change_me(request):
    if set(request.data) - {"name", "phone"}:
        raise Refused("not_allowed", "You can change only your name and phone number.")
    members.change(request.app, request.member, request.member["id"], request.data)
    return {}


@route("PATCH", "/members/{id}", ORGANISER)
def member_change(request):
    members.change(request.app, request.member, request.ids[0], request.data)
    return {}


@route("DELETE", "/members/{id}", ORGANISER)
def member_switch_off(request):
    members.switch_off(request.app, request.member, request.ids[0])
    return {}


@route("POST", "/members/{id}/erase", ORGANISER)
def member_erase(request):
    members.erase(request.app, request.member, request.ids[0])
    return {}


@route("GET", "/trips", MEMBER)
def trip_list(request):
    past = request.query.get("past", ["false"])[-1]
    if past not in ("true", "false"):
        raise invalid("past must be true or false.")
    return {"trips": trips.listing(request.app, request.member, past == "true")}


@route("POST", "/trips", ORGANISER)
def trip_create(request):
    return 201, {"id": trips.create(request.app, request.member, request.data)}


@route("GET", "/trips/{id}", MEMBER)
def trip_show(request):
    trip = trips.get(request.app, request.ids[0])
    return trips.view(request.app, trip, request.member, detail=True)


@route("PATCH", "/trips/{id}", ORGANISER)
def trip_change(request):
    trips.change(request.app, request.member, request.ids[0], request.data)
    return {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def trip_cancel(request):
    trips.cancel(request.app, request.member, request.ids[0])
    return {}


def booking_action(action, request):
    member_id = request.target()
    person = members.get(request.app, member_id)
    if not person["active"] and action in (bookings.sign_up, bookings.accept):
        raise Refused("not_found", "That member has been switched off.")
    trip = trips.get(request.app, request.ids[0])
    extra = (request.data,) if action is bookings.sign_up else ()
    return action(request.app, request.member, trip, member_id, *extra)


@route("POST", "/trips/{id}/signup", MEMBER)
def signup(request):
    return booking_action(bookings.sign_up, request)


@route("POST", "/trips/{id}/dropout", MEMBER)
def dropout(request):
    return booking_action(bookings.drop_out, request)


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(request):
    return booking_action(bookings.accept, request)


@route("DELETE", "/trips/{id}/guest", MEMBER)
def guest_remove(request):
    return booking_action(bookings.remove_guest, request)


@route("GET", "/log", ORGANISER)
def read_log(request):
    rows = request.app.db.all(
        "SELECT l.at, l.action, l.trip_id, a.email AS by_email, l.member_id, m.email AS email"
        " FROM log l JOIN members a ON a.id = l.actor_id"
        " LEFT JOIN members m ON m.id = l.member_id ORDER BY l.id")
    return {"log": [{
        "at": r["at"], "by": r["by_email"] or members.FORMER, "action": r["action"],
        "member": None if r["member_id"] is None else r["email"] or members.FORMER,
        "trip_id": r["trip_id"]} for r in rows]}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(request):
    return {"failures": request.app.mail.failures()}


@route("GET", "/export", ORGANISER)
def export(request):
    return transfer.export(request.app)


def dispatch(app, method, target, headers, body):
    """(status, reply) for one call. The whole call is one transaction."""
    url = urlsplit(target)
    for route_method, regex, who, handler in ROUTES:
        found = regex.match(url.path)
        if route_method == method and found:
            break
    else:
        raise Refused("not_found", "There is nothing at that address.")
    try:
        data = json.loads(body) if body.strip() else {}
    except (ValueError, RecursionError):
        raise invalid("The request body is not valid JSON.") from None
    if not isinstance(data, dict):
        raise invalid("The request body must be a JSON object.")

    request = Request(app, headers, parse_qs(url.query), data,
                      [int(i) for i in found.groups()])
    if handler is health:
        return 200, health(request)     # no database, so no waiting
    with app.db.transaction():
        if who != ANYONE:
            request.member = auth.caller(app, headers)
            if who == ORGANISER and not request.member["organiser"]:
                raise Refused("not_allowed", "Only organisers can do that.")
        result = handler(request)
    if method != "GET":
        app.mail.after_change()
    return result if isinstance(result, tuple) else (200, result)


class Handler(BaseHTTPRequestHandler):
    server_version = "club"
    timeout = 30

    def handle_call(self):
        try:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                raise invalid("The request body is too large or its length is wrong.")
            status, reply = dispatch(self.server.app, self.command, self.path,
                                     self.headers, self.rfile.read(length))
        except Refused as refused:
            status, reply = refused.status, {"error": refused.code, "message": refused.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
        payload = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_call

    def log_message(self, format, *args):
        logging.info("%s %s", self.address_string(), format % args)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 256        # many people may rush for a new trip

    def __init__(self, app):
        self.app = app
        super().__init__(("127.0.0.1", app.settings.port), Handler)
